"""Service for LLM-based job analysis and scoring against resume"""

import asyncio
import json
import logging
import os
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, AsyncGenerator

import httpx

from backend.config.analyzer_config import (
    ScoringBreakdown,
    apply_scoring_rubric,
    derive_disqualification,
    get_analyzer_config,
    render_fit_scoring_prompt,
    render_jd_extraction_prompt,
)
from backend.config.llm_config import get_llm_config
from backend.services.config_service import ConfigService
from backend.services.job_search_results_service import JobSearchResultsService, SavedJobResult

logger = logging.getLogger(__name__)


# Path to the default resume file
_CONFIG_DIR = Path(__file__).resolve().parents[1] / "config"
_DEFAULT_RESUME_PATH = _CONFIG_DIR / "resume.txt"


def _load_resume_from_file() -> str:
    """Load resume text from backend/config/resume.txt file."""
    if _DEFAULT_RESUME_PATH.exists():
        try:
            return _DEFAULT_RESUME_PATH.read_text(encoding="utf-8").strip()
        except Exception as e:
            logger.warning(f"Failed to load resume from file: {e}")
    return ""


@dataclass
class JobAnalysisResult:
    """Result of LLM analysis for a single job"""
    job_id: int
    score: int  # 0-100
    analysis: str
    notes: str  # Detailed reasoning notes
    is_mismatch: bool
    matched_skills: list[str] = None
    missing_skills: list[str] = None

    def to_dict(self) -> dict:
        return {
            "job_id": self.job_id,
            "score": self.score,
            "analysis": self.analysis,
            "notes": self.notes,
            "is_mismatch": self.is_mismatch,
            "matched_skills": self.matched_skills or [],
            "missing_skills": self.missing_skills or [],
        }


class JobLLMAnalyzerService:
    """Service for analyzing jobs against resume using LLM.

    Uses the JD-anchored two-pass pipeline defined in backend/config/analyzer.yaml:
      Pass 1 extracts a structured JD profile from the posting.
      Pass 2 evidence-matches the profile against the resume.
    The final score is recomputed in Python from the rubric, making the LLM's
    own score advisory.
    """

    def __init__(self):
        self.config_service = ConfigService()
        self.results_service = JobSearchResultsService()

        # Load LLM config from backend/config/llm.yaml.
        llm_config = get_llm_config()

        # Allow database overrides, fall back to YAML config
        self.ollama_url = self.config_service.get("ollama_url") or llm_config.url
        self.text_model = self.config_service.get("ollama_text_model") or llm_config.text_model
        self.api_mode = self.config_service.get("llm_api_mode") or llm_config.api_mode
        self.timeout = httpx.Timeout(
            llm_config.server.read_timeout or 120.0,
            connect=llm_config.server.connect_timeout
        )

        # Inference parameters from database or defaults
        temp_str = self.config_service.get("llm_temperature")
        self.temperature = float(temp_str) if temp_str else 0.0

        max_tok_str = self.config_service.get("llm_max_tokens")
        self.max_tokens = int(max_tok_str) if max_tok_str else 1024

        stream_value = self.config_service.get("llm_streaming")
        if stream_value is None:
            self.streaming = llm_config.streaming
        elif isinstance(stream_value, str):
            self.streaming = stream_value.lower() == "true"
        else:
            self.streaming = bool(stream_value)

        # Concurrency setting for parallel job analysis
        concurrency_str = self.config_service.get("llm_concurrency")
        self.concurrency = int(concurrency_str) if concurrency_str else llm_config.analysis.concurrency

    def _get_models_endpoint(self) -> str:
        """Get the models list endpoint based on API mode"""
        if self.api_mode == "openai":
            return f"{self.ollama_url}/v1/models"
        return f"{self.ollama_url}/api/tags"

    def _get_generate_endpoint(self) -> str:
        """Get the generation endpoint based on API mode"""
        if self.api_mode == "openai":
            return f"{self.ollama_url}/v1/chat/completions"
        return f"{self.ollama_url}/api/generate"

    async def get_status(self) -> dict:
        """Check if LLM is available for analysis"""
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(10.0)) as client:
                response = await client.get(self._get_models_endpoint())
                if response.status_code == 200:
                    data = response.json()

                    # Parse models based on API mode
                    if self.api_mode == "openai":
                        models = [m["id"] for m in data.get("data", [])]
                    else:
                        models = [m["name"] for m in data.get("models", [])]

                    model_ready = any(
                        m == self.text_model or m.startswith(f"{self.text_model}:") or self.text_model in m
                        for m in models
                    )
                    return {
                        "available": True,
                        "model": self.text_model,
                        "model_ready": model_ready,
                        "available_models": models,
                    }
        except Exception as e:
            logger.warning(f"LLM not available: {e}")

        return {
            "available": False,
            "model": self.text_model,
            "model_ready": False,
            "available_models": [],
        }

    def get_resume_text(self) -> str:
        """
        Get the resume text for analysis.

        Priority:
        1. Database config (allows user override via settings)
        2. File at backend/config/resume.txt (default)

        Returns:
            Resume text string
        """
        # Check for database override first
        db_resume = self.config_service.get("resume_text")
        if db_resume:
            return db_resume

        # Load from file
        return _load_resume_from_file()

    async def analyze_jobs(
        self,
        limit: int = 0,
        on_progress: Optional[callable] = None,
    ) -> list[JobAnalysisResult]:
        """
        Analyze unscored jobs against the resume.
        If limit is 0, analyze all unanalyzed jobs.
        Returns list of analysis results.
        """
        # Check LLM availability
        status = await self.get_status()
        if not status["available"] or not status["model_ready"]:
            raise ValueError(f"LLM not available. Model '{self.text_model}' not ready.")

        # Get resume text
        resume_text = self.get_resume_text()

        # Get unanalyzed jobs (limit=0 means get all)
        fetch_limit = limit if limit > 0 else 9999
        jobs = self.results_service.get_unanalyzed_jobs(limit=fetch_limit)
        if not jobs:
            return []

        results = []
        total = len(jobs)

        for i, job in enumerate(jobs):
            if on_progress:
                on_progress(i + 1, total, f"Analyzing: {job.title[:50]}...")

            try:
                result = await self._analyze_single_job(job, resume_text)
                if result:
                    results.append(result)

                    # Update database with analysis
                    self.results_service.update_llm_analysis(
                        job_id=result.job_id,
                        score=result.score,
                        analysis=result.analysis,
                        notes=result.notes,
                        is_mismatch=result.is_mismatch,
                    )

            except Exception as e:
                logger.error(f"Error analyzing job {job.id}: {e}")
                continue

        return results

    def _has_valid_description(self, job: SavedJobResult) -> bool:
        """Check if job has a valid description for analysis (at least 50 chars)"""
        if not job.description:
            return False
        desc = job.description.strip()
        if len(desc) < 50:
            return False
        # Also check for placeholder text
        lower_desc = desc.lower()
        if lower_desc in ("no description available", "no description", "n/a", "none"):
            return False
        return True

    async def analyze_jobs_stream(
        self,
        limit: int = 0,
        job_ids: Optional[list[int]] = None,
    ) -> AsyncGenerator[dict, None]:
        """
        Analyze jobs with streaming progress updates using concurrent processing.

        Args:
            limit: Max unanalyzed jobs to fetch (0 = all). Ignored if job_ids provided.
            job_ids: Specific job IDs to analyze (regardless of current analysis state).
                    If provided, these jobs are analyzed even if already analyzed.

        Yields progress dicts and final results.
        Jobs without valid descriptions (null, empty, or <50 chars) are skipped.
        Uses concurrent analysis (controlled by config.analysis.concurrency) for throughput.
        """
        # Check LLM availability
        status = await self.get_status()
        if not status["available"] or not status["model_ready"]:
            yield {"type": "error", "message": f"LLM not available. Model '{self.text_model}' not ready."}
            return

        resume_text = self.get_resume_text()

        # Get jobs to analyze
        if job_ids:
            # Analyze specific jobs by ID (force re-analysis)
            jobs = [self.results_service.get_result_by_id(jid) for jid in job_ids]
            jobs = [j for j in jobs if j is not None]  # Filter out not found
        else:
            # Get unanalyzed jobs (limit=0 means get all)
            fetch_limit = limit if limit > 0 else 9999
            jobs = self.results_service.get_unanalyzed_jobs(limit=fetch_limit)

        # Filter out jobs without valid descriptions
        skipped_jobs = [j for j in jobs if not self._has_valid_description(j)]
        jobs = [j for j in jobs if self._has_valid_description(j)]

        total = len(jobs)
        skipped_count = len(skipped_jobs)

        if total == 0:
            yield {"type": "complete", "analyzed": 0, "skipped": skipped_count, "results": []}
            return

        # Timing tracking
        start_time = time.time()

        # Send initial queue state with all job IDs
        queued_ids = [j.id for j in jobs]
        yield {
            "type": "start",
            "total": total,
            "queued_ids": queued_ids,
            "skipped_no_description": skipped_count,
            "concurrency": self.concurrency,
        }

        # Concurrent analysis using semaphore to limit parallel requests
        semaphore = asyncio.Semaphore(self.concurrency)
        results = []
        completed_count = 0

        async def analyze_with_semaphore(job, job_index: int):
            """Analyze a single job with semaphore-controlled concurrency"""
            async with semaphore:
                try:
                    result = await self._analyze_single_job(job, resume_text)
                    return ("success", job, job_index, result)
                except Exception as e:
                    return ("error", job, job_index, str(e))

        # Create tasks for all jobs
        tasks = [
            asyncio.create_task(analyze_with_semaphore(job, i))
            for i, job in enumerate(jobs)
        ]

        # Signal which jobs are starting (first batch up to concurrency limit)
        analyzing_jobs = jobs[:self.concurrency]
        for i, job in enumerate(analyzing_jobs):
            yield {
                "type": "analyzing",
                "job_id": job.id,
                "current": i + 1,
                "total": total,
                "job_title": job.title[:50],
                "company": job.company,
            }

        # Process results as they complete
        for coro in asyncio.as_completed(tasks):
            status_type, job, job_index, result_or_error = await coro
            completed_count += 1

            if status_type == "success" and result_or_error:
                result = result_or_error
                results.append(result)

                # Update database
                self.results_service.update_llm_analysis(
                    job_id=result.job_id,
                    score=result.score,
                    analysis=result.analysis,
                    notes=result.notes,
                    is_mismatch=result.is_mismatch,
                    matched_skills=result.matched_skills,
                    missing_skills=result.missing_skills,
                )

                # Calculate timing info
                elapsed_ms = int((time.time() - start_time) * 1000)
                remaining = total - completed_count
                avg_per_job_ms = elapsed_ms / completed_count if completed_count > 0 else 0
                eta_ms = int(avg_per_job_ms * remaining)

                yield {
                    "type": "analyzed",
                    "job_id": result.job_id,
                    "score": result.score,
                    "is_mismatch": result.is_mismatch,
                    "analysis": result.analysis,
                    "completed": completed_count,
                    "total": total,
                    "elapsed_ms": elapsed_ms,
                    "eta_ms": eta_ms,
                    "avg_per_job_ms": int(avg_per_job_ms),
                }
            elif status_type == "error":
                yield {"type": "job_error", "job_id": job.id, "message": result_or_error}

            # Signal next job starting if there are more in queue
            next_index = self.concurrency + completed_count - 1
            if next_index < total:
                next_job = jobs[next_index]
                yield {
                    "type": "analyzing",
                    "job_id": next_job.id,
                    "current": next_index + 1,
                    "total": total,
                    "job_title": next_job.title[:50],
                    "company": next_job.company,
                }

        total_time_ms = int((time.time() - start_time) * 1000)
        yield {
            "type": "complete",
            "analyzed": len(results),
            "skipped": skipped_count,
            "results": [r.to_dict() for r in results],
            "total_time_ms": total_time_ms,
        }

    async def _extract_jd_profile(
        self,
        job: SavedJobResult,
    ) -> Optional[dict]:
        """
        Pass 1: extract a structured JD profile from the posting.

        Returns the parsed profile dict, or None if generation/parsing fails.
        Never raises — failures are logged and surface as skipped jobs upstream.
        """
        cfg = get_analyzer_config()
        prompt = render_jd_extraction_prompt(
            job_title=job.title or "",
            company=job.company or "",
            location=job.location or "Not specified",
            description=job.description or "No description available",
            config=cfg,
        )

        try:
            response = await self._generate_text(prompt)
        except Exception as e:
            logger.error(f"Pass 1 generation failed for job {job.id}: {e}")
            return None

        if not response:
            logger.warning(f"Pass 1 returned empty response for job {job.id}")
            return None

        profile = self._parse_json_response(response)
        if not profile:
            logger.warning(f"Pass 1 JSON parse failed for job {job.id}")
            return None

        return profile

    async def _score_against_resume(
        self,
        job: SavedJobResult,
        resume_text: str,
        jd_profile: dict,
    ) -> Optional[dict]:
        """
        Pass 2: ask the LLM to evidence-match the JD profile against the resume.
        Returns parsed JSON from the model, or None on failure.
        """
        prompt = render_fit_scoring_prompt(resume_text, jd_profile)

        try:
            response = await self._generate_text(prompt)
        except Exception as e:
            logger.error(f"Pass 2 generation failed for job {job.id}: {e}")
            return None

        if not response:
            logger.warning(f"Pass 2 returned empty response for job {job.id}")
            return None

        data = self._parse_json_response(response)
        if not data:
            logger.warning(f"Pass 2 JSON parse failed for job {job.id}")
            return None

        return data

    async def _analyze_single_job(
        self,
        job: SavedJobResult,
        resume_text: str,
    ) -> Optional[JobAnalysisResult]:
        """
        Analyze a single job using the JD-anchored two-pass pipeline.

        Pass 1 extracts the JD profile. If disqualified, short-circuit with the
        disqualifier's configured score/reason. Otherwise Pass 2 gathers
        evidence, and Python re-computes the final score from the rubric.
        """
        cfg = get_analyzer_config()

        profile = await self._extract_jd_profile(job)
        if not profile:
            return None

        # Disqualifier short-circuit.
        # First honor the Pass 1 model's own flag, then derive deterministically
        # from the extracted profile + candidate facts as a safety net.
        dq = None
        if bool(profile.get("disqualified")):
            dq = cfg.get_disqualifier(profile.get("disqualification_reason") or "")
            if dq is None:
                logger.warning(
                    f"Job {job.id} flagged disqualified with unknown reason "
                    f"'{profile.get('disqualification_reason')}'; "
                    "falling back to derivation"
                )
        if dq is None:
            dq = derive_disqualification(profile, cfg)

        if dq is not None:
            return JobAnalysisResult(
                job_id=job.id,
                score=dq.score,
                analysis=f"Disqualified: {dq.reason}",
                notes=self._render_disqualified_notes(profile, dq.reason),
                is_mismatch=True,
                matched_skills=[],
                missing_skills=[str(s) for s in profile.get("must_have_skills", []) or []],
            )

        # Pass 2: evidence scoring
        pass2 = await self._score_against_resume(job, resume_text, profile)
        if not pass2:
            return None

        evidence = pass2.get("evidence") or {}
        if not isinstance(evidence, dict):
            evidence = {}

        # Hint for preferred-bonus computation: the LLM's own matched_skills list.
        raw_matched = pass2.get("matched_skills", [])
        if not isinstance(raw_matched, list):
            raw_matched = []
        matched_hint = [str(s) for s in raw_matched if s]
        # Pass via a private key in the evidence dict so the rubric can use it
        # without expanding the public Pass 2 schema.
        evidence_with_hint = dict(evidence)
        evidence_with_hint["_matched_skills_hint"] = matched_hint

        breakdown = apply_scoring_rubric(
            evidence=evidence_with_hint,
            jd_profile=profile,
            job_title=job.title or "",
            candidate_years_experience=cfg.candidate_facts.years_experience,
            config=cfg,
        )

        # Trust the breakdown's matched/missing must-haves as the source of
        # truth for skills lists. Fall back to the model's lists for any
        # preferred skills it highlighted.
        matched_skills = list(breakdown.matched_must_haves) + list(breakdown.matched_preferred)
        missing_skills = list(breakdown.missing_must_haves)
        for s in (pass2.get("missing_skills") or []):
            s = str(s).strip()
            if s and s not in missing_skills and s not in matched_skills:
                missing_skills.append(s)

        analysis_text = str(pass2.get("analysis") or "").strip()
        if not analysis_text:
            analysis_text = self._fallback_analysis(breakdown, profile)

        notes_text = self._render_scoring_notes(breakdown, profile, evidence)

        return JobAnalysisResult(
            job_id=job.id,
            score=breakdown.score,
            analysis=analysis_text,
            notes=notes_text,
            is_mismatch=breakdown.is_mismatch,
            matched_skills=matched_skills,
            missing_skills=missing_skills,
        )

    # ------------------------------------------------------------------
    # Notes rendering
    # ------------------------------------------------------------------

    @staticmethod
    def _truncate(value: Optional[str], limit: int = 120) -> str:
        if not value:
            return ""
        s = str(value).strip()
        if len(s) <= limit:
            return s
        return s[: limit - 1].rstrip() + "…"

    def _render_disqualified_notes(self, profile: dict, reason: str) -> str:
        """Short notes block used when Pass 1 disqualifies the job."""
        parts: list[str] = [f"Disqualified: {reason}"]
        role = profile.get("role_category")
        if role:
            parts.append(f"Role category: {role}")
        clearance = profile.get("clearance") or {}
        if isinstance(clearance, dict) and clearance.get("required"):
            parts.append(
                f"Clearance required: {clearance.get('type') or 'unspecified'}"
            )
        years = profile.get("years_experience_required")
        if years:
            parts.append(f"Experience required: {years} years")
        return "\n".join(parts)

    def _render_scoring_notes(
        self,
        breakdown: ScoringBreakdown,
        profile: dict,
        evidence: dict,
    ) -> str:
        """Compact human-readable breakdown shown in the UI's notes field."""
        lines: list[str] = []

        # Must-have evidence
        lines.append("Must-have requirements:")
        mh_evidence = evidence.get("must_have_evidence") or []
        mh_by_name = {}
        for item in mh_evidence:
            if isinstance(item, dict):
                req = str(item.get("requirement") or "").strip()
                if req:
                    mh_by_name[req.lower()] = item
        must_haves = [str(s) for s in (profile.get("must_have_skills") or []) if s]
        if not must_haves:
            lines.append("  (none extracted)")
        for req in must_haves:
            item = mh_by_name.get(req.lower()) or {}
            found = bool(item.get("found"))
            if not found:
                lines.append(f"  - {req} [MISSING]")
                continue
            match_type = str(item.get("match_type") or "").strip().lower()
            quote = self._truncate(item.get("resume_quote"))
            rationale = self._truncate(item.get("rationale"))
            if match_type == "inferred" or (not quote and rationale):
                support = rationale or quote or "resume context"
                lines.append(f'  - {req} [INFERRED: {support}]')
            elif quote:
                lines.append(f'  - {req} [MATCHED: "{quote}"]')
            else:
                lines.append(f"  - {req} [MATCHED]")

        # Preferred skills
        preferred = [str(s) for s in (profile.get("preferred_skills") or []) if s]
        if preferred:
            lines.append("")
            lines.append(
                f"Preferred matched: {len(breakdown.matched_preferred)}/{len(preferred)}"
            )
            if breakdown.matched_preferred:
                lines.append("  + " + ", ".join(breakdown.matched_preferred))

        # Experience
        exp = evidence.get("experience") or {}
        if isinstance(exp, dict):
            required = exp.get("required_years") or profile.get("years_experience_required")
            candidate = exp.get("candidate_years")
            met = exp.get("met")
            if required is not None:
                lines.append("")
                lines.append(
                    f"Experience: required {required}, candidate {candidate if candidate is not None else '?'}, "
                    f"met={bool(met)}"
                )

        # Clearance
        clearance = evidence.get("clearance") or {}
        if isinstance(clearance, dict) and clearance.get("required"):
            lines.append(
                f"Clearance: required={clearance.get('required')}, "
                f"candidate_has={clearance.get('candidate_has')}, "
                f"met={clearance.get('met')}"
            )

        # Scoring math
        lines.append("")
        lines.append("Scoring:")
        for step in breakdown.steps:
            lines.append(f"  - {step}")
        lines.append(f"  = final {breakdown.score}")
        if breakdown.must_have_capped:
            lines.append("  (capped by missing must-have)")
        if breakdown.seniority_capped:
            lines.append("  (capped by seniority keyword)")

        return "\n".join(lines)

    def _fallback_analysis(self, breakdown: ScoringBreakdown, profile: dict) -> str:
        """Generate a short analysis line if the LLM omitted one."""
        if breakdown.missing_must_haves:
            return (
                f"Missing {len(breakdown.missing_must_haves)} must-have requirement(s) "
                f"({', '.join(breakdown.missing_must_haves[:3])}); "
                f"coverage {len(breakdown.matched_must_haves)}/{breakdown.total_must_haves}."
            )
        role = profile.get("role_category") or "role"
        return (
            f"Covered {len(breakdown.matched_must_haves)}/{breakdown.total_must_haves} "
            f"must-have requirements for this {role}."
        )

    async def _generate_text(self, prompt: str) -> Optional[str]:
        """Generate text using configured LLM API"""
        # Build payload based on API mode
        if self.api_mode == "openai":
            payload = {
                "model": self.text_model,
                "messages": [{"role": "user", "content": prompt}],
                "stream": self.streaming,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
            }
        else:
            payload = {
                "model": self.text_model,
                "prompt": prompt,
                "stream": self.streaming,
                "options": {
                    "temperature": self.temperature,
                    "num_predict": self.max_tokens,
                },
            }

        stream_timeout = httpx.Timeout(None, connect=60.0)

        try:
            async with httpx.AsyncClient(timeout=stream_timeout) as client:
                if self.streaming:
                    async with client.stream(
                        "POST",
                        self._get_generate_endpoint(),
                        json=payload,
                    ) as response:
                        if response.status_code != 200:
                            error_text = await response.aread()
                            logger.error(f"LLM error: {response.status_code} - {error_text.decode()}")
                            return None

                        full_response = ""
                        async for line in response.aiter_lines():
                            if line:
                                # Handle OpenAI SSE format
                                if self.api_mode == "openai":
                                    if line.startswith("data: "):
                                        data = line[6:]
                                        if data == "[DONE]":
                                            break
                                        try:
                                            chunk = json.loads(data)
                                            delta = chunk.get("choices", [{}])[0].get("delta", {})
                                            if "content" in delta:
                                                full_response += delta["content"]
                                            elif "reasoning_content" in delta:
                                                full_response += delta["reasoning_content"]
                                        except json.JSONDecodeError:
                                            continue
                                else:
                                    # Handle Ollama format
                                    try:
                                        chunk = json.loads(line)
                                        if "response" in chunk:
                                            full_response += chunk["response"]
                                        if chunk.get("done", False):
                                            break
                                    except json.JSONDecodeError:
                                        continue

                        return full_response if full_response else None

                response = await client.post(
                    self._get_generate_endpoint(),
                    json=payload,
                )
                if response.status_code != 200:
                    logger.error(f"LLM error: {response.status_code} - {response.text}")
                    return None

                data = response.json()
                if self.api_mode == "openai":
                    choices = data.get("choices", [])
                    if not choices:
                        return None
                    message = choices[0].get("message", {})
                    content = message.get("content")
                    if content:
                        return content
                    return message.get("reasoning_content")

                return data.get("response")

        except Exception as e:
            logger.error(f"Error generating text: {e}")
            return None

    def _parse_json_response(self, response: str) -> Optional[dict]:
        """Parse JSON from LLM response, handling thinking tags and markdown code blocks"""
        # Remove thinking tags if present (deepseek-r1 style)
        cleaned = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL)

        # Remove markdown code blocks if present (```json or ```python etc.)
        # Handle opening: ```python, ```json, ``` with optional newline
        cleaned = re.sub(r'```\w*\n?', '', cleaned)
        # Handle closing: ``` with optional preceding newline
        cleaned = re.sub(r'\n?```', '', cleaned)

        # Fix invalid JSON escape sequences (LLMs sometimes escape chars that don't need it)
        # Valid JSON escapes: \" \\ \/ \b \f \n \r \t \uXXXX
        # Remove invalid escapes like \- \. \' etc. by replacing \X with X for non-valid escapes
        cleaned = re.sub(r'\\([^"\\/bfnrtu])', r'\1', cleaned)

        cleaned = cleaned.strip()

        try:
            # Try direct parse first
            return json.loads(cleaned)
        except json.JSONDecodeError:
            pass

        # Try to extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', cleaned)
        if json_match:
            try:
                return json.loads(json_match.group())
            except json.JSONDecodeError:
                pass

        logger.warning(f"Could not parse JSON from response: {response[:200]}")
        return None
