"""Job Analyzer Configuration loader.

Provides centralized access to analyzer settings from backend/config/analyzer.yaml:
candidate facts, disqualifier rules, scoring rubric, and prompt templates for
the two-pass JD-anchored scoring pipeline.
"""

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path
from typing import Any, Optional

import yaml


# --------------------------------------------------------------------
# Dataclasses
# --------------------------------------------------------------------

@dataclass
class CandidateFacts:
    """Immutable facts about the candidate surfaced to the scoring LLM."""
    security_clearance: bool = False
    veteran: bool = False
    disabled: bool = False
    years_experience: int = 0
    location: str = ""
    extra: dict = field(default_factory=dict)

    def to_display_block(self) -> str:
        """Render as a bullet list for prompt injection."""
        lines = [
            f"- Security clearance: {str(self.security_clearance).lower()}",
            f"- Veteran: {str(self.veteran).lower()}",
            f"- Disabled: {str(self.disabled).lower()}",
            f"- Years of professional experience: {self.years_experience}",
            f"- Location: {self.location or 'unspecified'}",
        ]
        for k, v in self.extra.items():
            lines.append(f"- {k}: {v}")
        return "\n".join(lines)


@dataclass
class Disqualifier:
    """A single disqualifier rule."""
    id: str
    score: int
    reason: str
    keywords: list[str] = field(default_factory=list)
    exceptions: list[str] = field(default_factory=list)
    semantic: bool = False

    def to_display_block(self) -> str:
        """Render a readable block for the Pass 1 prompt."""
        lines = [f"- id: {self.id}"]
        lines.append(f"  reason_if_fired: {self.reason}")
        if self.semantic:
            lines.append(
                "  trigger: SEMANTIC — infer from posting context, role_category, "
                "or candidacy restrictions. Do not require keyword matches."
            )
        else:
            if self.keywords:
                lines.append(
                    "  trigger_keywords (case-insensitive substring match): "
                    + ", ".join(self.keywords)
                )
            if self.exceptions:
                lines.append(
                    "  exceptions (do NOT disqualify if posting contains): "
                    + ", ".join(self.exceptions)
                )
        return "\n".join(lines)


@dataclass
class SeniorityClamp:
    keywords: list[str] = field(default_factory=list)
    max_score: int = 40


@dataclass
class ScoreClamp:
    min: int = 0
    max: int = 100


@dataclass
class ScoringRubric:
    """Deterministic scoring rubric applied server-side after Pass 2."""
    base_coverage_weight: int = 70
    preferred_bonus_per: int = 2
    preferred_bonus_cap: int = 15
    experience_penalties: dict[int, int] = field(default_factory=dict)
    seniority_clamp: SeniorityClamp = field(default_factory=SeniorityClamp)
    must_have_missing_cap: int = 35
    clamp: ScoreClamp = field(default_factory=ScoreClamp)

    def to_display_block(self) -> str:
        """Render a plain-English rubric for the Pass 2 prompt."""
        exp_parts = [
            f"short by {yrs}yr → -{pen}"
            for yrs, pen in sorted(self.experience_penalties.items())
        ]
        sen_kw = ", ".join(repr(k) for k in self.seniority_clamp.keywords)
        return (
            f"- Base = round(coverage * {self.base_coverage_weight}), where "
            f"coverage = matched_must_haves / total_must_haves (1.0 if none).\n"
            f"- +{self.preferred_bonus_per} per matched preferred skill, "
            f"capped at +{self.preferred_bonus_cap}.\n"
            f"- Experience short-fall penalties: "
            + ("; ".join(exp_parts) if exp_parts else "none")
            + ".\n"
            f"- If job title contains any of [{sen_kw}], cap final score at "
            f"{self.seniority_clamp.max_score}.\n"
            f"- If ANY must-have requirement lacks resume evidence, cap final "
            f"score at {self.must_have_missing_cap} and set is_mismatch=true.\n"
            f"- Clamp final score to [{self.clamp.min}, {self.clamp.max}]."
        )


@dataclass
class AnalyzerPrompts:
    """Raw prompt templates with .format() placeholders."""
    jd_extraction: str = ""
    fit_scoring: str = ""


@dataclass
class AnalyzerConfig:
    """Complete analyzer configuration."""
    candidate_facts: CandidateFacts = field(default_factory=CandidateFacts)
    disqualifiers: list[Disqualifier] = field(default_factory=list)
    scoring: ScoringRubric = field(default_factory=ScoringRubric)
    prompts: AnalyzerPrompts = field(default_factory=AnalyzerPrompts)

    def get_disqualifier(self, dq_id: Optional[str]) -> Optional[Disqualifier]:
        """Look up a disqualifier by its id."""
        if not dq_id:
            return None
        for dq in self.disqualifiers:
            if dq.id == dq_id:
                return dq
        return None


# --------------------------------------------------------------------
# Loading / parsing
# --------------------------------------------------------------------

_KNOWN_CANDIDATE_FIELDS = {
    "security_clearance", "veteran", "disabled", "years_experience", "location",
}


def _find_config_path() -> Path:
    """Find analyzer.yaml, checking multiple locations."""
    # Primary location: backend/config/analyzer.yaml (next to this module).
    config_path = Path(__file__).with_name("analyzer.yaml")
    if config_path.exists():
        return config_path

    cwd_config = Path.cwd() / "backend" / "config" / "analyzer.yaml"
    if cwd_config.exists():
        return cwd_config

    # Backward compatibility for older project layout.
    legacy_cwd_config = Path.cwd() / "config" / "analyzer.yaml"
    if legacy_cwd_config.exists():
        return legacy_cwd_config

    env_path = os.environ.get("JAM_ANALYZER_CONFIG")
    if env_path and Path(env_path).exists():
        return Path(env_path)

    return config_path


def _load_config_from_file(path: Path) -> dict:
    if not path.exists():
        return {}
    with open(path, "r") as f:
        return yaml.safe_load(f) or {}


def _parse_candidate_facts(data: dict) -> CandidateFacts:
    extra = {k: v for k, v in data.items() if k not in _KNOWN_CANDIDATE_FIELDS}
    return CandidateFacts(
        security_clearance=bool(data.get("security_clearance", False)),
        veteran=bool(data.get("veteran", False)),
        disabled=bool(data.get("disabled", False)),
        years_experience=int(data.get("years_experience", 0) or 0),
        location=str(data.get("location", "") or ""),
        extra=extra,
    )


def _parse_disqualifiers(data: list) -> list[Disqualifier]:
    out: list[Disqualifier] = []
    for entry in data or []:
        if not isinstance(entry, dict) or "id" not in entry:
            continue
        out.append(Disqualifier(
            id=str(entry["id"]),
            score=int(entry.get("score", 10)),
            reason=str(entry.get("reason", "Disqualified")),
            keywords=[str(k) for k in entry.get("keywords", []) or []],
            exceptions=[str(k) for k in entry.get("exceptions", []) or []],
            semantic=bool(entry.get("semantic", False)),
        ))
    return out


def _parse_scoring(data: dict) -> ScoringRubric:
    data = data or {}
    exp_pen_raw = data.get("experience_penalties", {}) or {}
    exp_pen = {int(k): int(v) for k, v in exp_pen_raw.items()}

    sc_raw = data.get("seniority_clamp", {}) or {}
    seniority = SeniorityClamp(
        keywords=[str(k) for k in sc_raw.get("keywords", []) or []],
        max_score=int(sc_raw.get("max_score", 40)),
    )

    clamp_raw = data.get("clamp", {}) or {}
    clamp = ScoreClamp(
        min=int(clamp_raw.get("min", 0)),
        max=int(clamp_raw.get("max", 100)),
    )

    return ScoringRubric(
        base_coverage_weight=int(data.get("base_coverage_weight", 70)),
        preferred_bonus_per=int(data.get("preferred_bonus_per", 2)),
        preferred_bonus_cap=int(data.get("preferred_bonus_cap", 15)),
        experience_penalties=exp_pen,
        seniority_clamp=seniority,
        must_have_missing_cap=int(data.get("must_have_missing_cap", 35)),
        clamp=clamp,
    )


def _parse_prompts(data: dict) -> AnalyzerPrompts:
    data = data or {}
    return AnalyzerPrompts(
        jd_extraction=str(data.get("jd_extraction", "")),
        fit_scoring=str(data.get("fit_scoring", "")),
    )


def _parse_config(data: dict) -> AnalyzerConfig:
    return AnalyzerConfig(
        candidate_facts=_parse_candidate_facts(data.get("candidate_facts", {}) or {}),
        disqualifiers=_parse_disqualifiers(data.get("disqualifiers", []) or []),
        scoring=_parse_scoring(data.get("scoring", {}) or {}),
        prompts=_parse_prompts(data.get("prompts", {}) or {}),
    )


@lru_cache(maxsize=1)
def get_analyzer_config() -> AnalyzerConfig:
    """Return cached analyzer config. Call reload_config() to refresh."""
    path = _find_config_path()
    raw = _load_config_from_file(path)
    return _parse_config(raw)


def reload_config() -> AnalyzerConfig:
    """Clear cache and reload from disk."""
    get_analyzer_config.cache_clear()
    return get_analyzer_config()


# --------------------------------------------------------------------
# Prompt rendering helpers
# --------------------------------------------------------------------

def _render_disqualifier_block(config: AnalyzerConfig) -> str:
    if not config.disqualifiers:
        return "(none)"
    return "\n\n".join(dq.to_display_block() for dq in config.disqualifiers)


def render_jd_extraction_prompt(
    job_title: str,
    company: str,
    location: str,
    description: str,
    config: Optional[AnalyzerConfig] = None,
) -> str:
    """Render the Pass 1 prompt from config, interpolating JD fields."""
    cfg = config or get_analyzer_config()
    return cfg.prompts.jd_extraction.format(
        disqualifier_rules=_render_disqualifier_block(cfg),
        job_title=job_title or "",
        company=company or "",
        location=location or "Not specified",
        description=description or "No description available",
    )


def render_fit_scoring_prompt(
    resume_text: str,
    jd_profile: dict,
    config: Optional[AnalyzerConfig] = None,
) -> str:
    """Render the Pass 2 prompt from config, interpolating evidence inputs."""
    cfg = config or get_analyzer_config()
    return cfg.prompts.fit_scoring.format(
        candidate_facts=cfg.candidate_facts.to_display_block(),
        resume_text=resume_text or "(empty)",
        jd_profile=json.dumps(jd_profile, indent=2, ensure_ascii=False),
        scoring_rubric=cfg.scoring.to_display_block(),
    )


# --------------------------------------------------------------------
# Auto-disqualification derived from extracted JD profile
# --------------------------------------------------------------------

# Role categories considered an acceptable technology-adjacent role. Anything
# outside this set trips the `wrong_field` rule (if configured).
_ACCEPTED_ROLE_CATEGORIES = {
    "software", "data", "design", "operations", "devops", "other",
}


def derive_disqualification(
    profile: dict,
    config: Optional[AnalyzerConfig] = None,
) -> Optional[Disqualifier]:
    """
    Auto-trigger disqualifier rules from the extracted JD profile + candidate
    facts, independent of the Pass 1 `disqualified` flag.

    This is the safety net: if Pass 1 correctly extracts that a posting
    requires a clearance the candidate does not hold, we short-circuit even
    when the LLM failed to set `disqualified: true`.

    Returns the first matching Disqualifier, or None.
    """
    cfg = config or get_analyzer_config()
    facts = cfg.candidate_facts
    profile = profile or {}

    for dq in cfg.disqualifiers:
        if dq.id == "clearance":
            clearance = profile.get("clearance") or {}
            if bool(clearance.get("required")) and not facts.security_clearance:
                return dq

        elif dq.id == "internship":
            level = _normalize(profile.get("seniority_level"))
            if level in ("intern", "internship"):
                return dq
            category = _normalize(profile.get("role_category"))
            if category in ("intern", "internship"):
                return dq

        elif dq.id == "wrong_field":
            category = _normalize(profile.get("role_category"))
            if category and category not in _ACCEPTED_ROLE_CATEGORIES:
                return dq

        elif dq.id == "veteran_targeting":
            # Purely semantic; rely on the Pass 1 model flagging it via
            # `disqualification_reason`. No deterministic signal to use here.
            continue

    return None


# --------------------------------------------------------------------
# Deterministic scoring
# --------------------------------------------------------------------

@dataclass
class ScoringBreakdown:
    """Result of applying the rubric; suitable for rendering into notes."""
    score: int
    is_mismatch: bool
    matched_must_haves: list[str]
    missing_must_haves: list[str]
    matched_preferred: list[str]
    total_must_haves: int
    coverage: float
    base: int
    preferred_bonus: int
    experience_penalty: int
    seniority_capped: bool
    must_have_capped: bool
    steps: list[str]


def _normalize(s: Any) -> str:
    return str(s or "").strip().lower()


def _title_triggers_seniority(title: str, clamp: SeniorityClamp) -> bool:
    t = (title or "").lower()
    for kw in clamp.keywords:
        if not kw:
            continue
        if kw.lower() in t:
            return True
    return False


def _experience_penalty(
    required: Optional[int],
    candidate: int,
    penalties: dict[int, int],
) -> tuple[int, Optional[int]]:
    """Return (penalty, years_short) for a given requirement."""
    if required is None or required <= 0 or not penalties:
        return 0, None
    short = max(0, int(required) - int(candidate or 0))
    if short <= 0:
        return 0, 0
    # Use the largest key that is <= short (e.g. "3" bucket covers 3+).
    applicable_keys = sorted(k for k in penalties.keys() if k <= short)
    if applicable_keys:
        bucket = applicable_keys[-1]
    else:
        bucket = min(penalties.keys())
    return int(penalties[bucket]), short


def apply_scoring_rubric(
    evidence: dict,
    jd_profile: dict,
    job_title: str,
    candidate_years_experience: int,
    config: Optional[AnalyzerConfig] = None,
) -> ScoringBreakdown:
    """
    Deterministically compute the final score from the LLM's evidence output.
    The model's own `score` field is ignored; we trust only the evidence.
    """
    cfg = config or get_analyzer_config()
    rubric = cfg.scoring

    must_haves_raw = jd_profile.get("must_have_skills") or []
    preferred_raw = jd_profile.get("preferred_skills") or []
    must_haves = [str(s) for s in must_haves_raw if str(s).strip()]
    preferred = [str(s) for s in preferred_raw if str(s).strip()]

    must_have_evidence = evidence.get("must_have_evidence") or []

    # Build a lookup of requirement -> found using normalized keys.
    found_map: dict[str, bool] = {}
    for item in must_have_evidence:
        if not isinstance(item, dict):
            continue
        req = _normalize(item.get("requirement"))
        if not req:
            continue
        found_map[req] = bool(item.get("found", False))

    matched_must: list[str] = []
    missing_must: list[str] = []
    for req in must_haves:
        if found_map.get(_normalize(req), False):
            matched_must.append(req)
        else:
            missing_must.append(req)

    total_must = len(must_haves)
    if total_must == 0:
        coverage = 1.0
    else:
        coverage = len(matched_must) / total_must

    base = round(coverage * rubric.base_coverage_weight)

    # Preferred bonus: count how many preferred appear as matched at any level.
    # We use the LLM's top-level matched_skills list intersected with preferred.
    matched_skills_raw = evidence.get("_matched_skills_hint") or []
    matched_skills_norm = {_normalize(s) for s in matched_skills_raw}
    matched_pref: list[str] = [
        p for p in preferred if _normalize(p) in matched_skills_norm
    ]
    preferred_bonus = min(
        rubric.preferred_bonus_cap,
        len(matched_pref) * rubric.preferred_bonus_per,
    )

    # Experience penalty
    required_years = jd_profile.get("years_experience_required")
    try:
        required_years_int = int(required_years) if required_years is not None else None
    except (TypeError, ValueError):
        required_years_int = None
    exp_penalty, years_short = _experience_penalty(
        required_years_int,
        candidate_years_experience,
        rubric.experience_penalties,
    )

    score = base + preferred_bonus - exp_penalty
    steps: list[str] = [
        f"coverage {len(matched_must)}/{total_must} -> base {base}",
    ]
    if preferred_bonus:
        steps.append(
            f"+{preferred_bonus} preferred bonus "
            f"({len(matched_pref)} matched)"
        )
    if exp_penalty:
        steps.append(
            f"-{exp_penalty} experience (short by {years_short}yr of "
            f"{required_years_int})"
        )

    # Seniority clamp
    seniority_capped = False
    if _title_triggers_seniority(job_title, rubric.seniority_clamp):
        if score > rubric.seniority_clamp.max_score:
            steps.append(
                f"seniority clamp -> {rubric.seniority_clamp.max_score}"
            )
            score = rubric.seniority_clamp.max_score
            seniority_capped = True

    # Must-have missing cap
    must_have_capped = False
    is_mismatch = False
    if missing_must:
        is_mismatch = True
        if score > rubric.must_have_missing_cap:
            steps.append(
                f"must-have cap ({len(missing_must)} missing) -> "
                f"{rubric.must_have_missing_cap}"
            )
            score = rubric.must_have_missing_cap
            must_have_capped = True

    # Final clamp
    score = max(rubric.clamp.min, min(rubric.clamp.max, int(score)))

    return ScoringBreakdown(
        score=score,
        is_mismatch=is_mismatch,
        matched_must_haves=matched_must,
        missing_must_haves=missing_must,
        matched_preferred=matched_pref,
        total_must_haves=total_must,
        coverage=coverage,
        base=base,
        preferred_bonus=preferred_bonus,
        experience_penalty=exp_penalty,
        seniority_capped=seniority_capped,
        must_have_capped=must_have_capped,
        steps=steps,
    )


# --------------------------------------------------------------------
# Convenience
# --------------------------------------------------------------------

def get_config() -> AnalyzerConfig:
    """Alias for get_analyzer_config()."""
    return get_analyzer_config()
