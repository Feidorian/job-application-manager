"use client";

import { useMemo, useState } from "react";
import { Sparkles, Upload } from "lucide-react";
import { toast } from "sonner";

import type { Resume } from "@/lib/types";
import { Autocomplete } from "@/components/ui/combobox";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";
import { StructuredContentEditor } from "@/components/resumes/structured-content-editor";

export interface ResumeFormSubmitPayload {
  label: string;
  description: string | null;
  extractedText: string | null;
  structuredContent: Record<string, unknown> | null;
  file: File | null;
}

interface ResumeFormProps {
  mode: "create" | "edit";
  existingLabels: string[];
  existingResumes: Resume[];
  initialResume?: Resume | null;
  isSubmitting: boolean;
  onCancel: () => void;
  onSubmit: (payload: ResumeFormSubmitPayload) => Promise<void> | void;
}

const normalize = (value: string) => value.trim().toLowerCase();

const getNextVersion = (label: string, resumes: Resume[]) => {
  const normalizedLabel = normalize(label);
  if (!normalizedLabel) {
    return 1;
  }

  const matches = resumes.filter(
    (resume) => normalize(resume.label) === normalizedLabel
  );
  if (matches.length === 0) {
    return 1;
  }
  return Math.max(...matches.map((resume) => resume.version)) + 1;
};

export function ResumeForm({
  mode,
  existingLabels,
  existingResumes,
  initialResume,
  isSubmitting,
  onCancel,
  onSubmit,
}: ResumeFormProps) {
  const [label, setLabel] = useState(initialResume?.label ?? "");
  const [description, setDescription] = useState(initialResume?.description ?? "");
  const [file, setFile] = useState<File | null>(null);
  const [extractedText, setExtractedText] = useState(initialResume?.extracted_text ?? "");
  const [structuredContent, setStructuredContent] = useState<Record<string, unknown> | null>(
    initialResume?.structured_content ?? null
  );
  const [structuredContentIsValid, setStructuredContentIsValid] = useState(true);
  const [errors, setErrors] = useState<{ label?: string; file?: string }>({});

  const computedVersion = useMemo(() => {
    if (mode === "edit" && initialResume) {
      return initialResume.version;
    }
    return getNextVersion(label, existingResumes);
  }, [mode, initialResume, label, existingResumes]);

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();

    const nextErrors: { label?: string; file?: string } = {};
    if (!label.trim()) {
      nextErrors.label = "Label is required.";
    }
    if (mode === "create" && !file) {
      nextErrors.file = "PDF file is required.";
    }
    if (!structuredContentIsValid) {
      return;
    }
    setErrors(nextErrors);
    if (Object.keys(nextErrors).length > 0) {
      return;
    }

    await onSubmit({
      label: label.trim(),
      description: description.trim() || null,
      extractedText: extractedText.trim() || null,
      structuredContent,
      file,
    });
  };

  const isCreateReady =
    !!label.trim() && !!file && structuredContentIsValid && !isSubmitting;
  const isEditReady =
    !!label.trim() && structuredContentIsValid && !isSubmitting;
  const isSubmitDisabled = mode === "create" ? !isCreateReady : !isEditReady;
  const canUseAiPrefill = !!file;

  return (
    <form onSubmit={handleSubmit} className="space-y-4">
      <div className="grid gap-4 md:grid-cols-[minmax(0,1fr)_120px]">
        <div className="space-y-2">
          <Label htmlFor="resume-label">
            Label <span className="text-destructive">*</span>
          </Label>
          {mode === "create" ? (
            <Autocomplete
              options={existingLabels}
              value={label}
              onChange={setLabel}
              placeholder="Select existing label or type a new one"
            />
          ) : (
            <Input id="resume-label" value={label} readOnly />
          )}
          {errors.label && <p className="text-sm text-destructive">{errors.label}</p>}
        </div>

        <div className="space-y-2">
          <Label htmlFor="resume-version">
            Version <span className="text-destructive">*</span>
          </Label>
          <Input id="resume-version" value={String(computedVersion)} readOnly />
          <p className="text-xs text-muted-foreground">
            Preview only. Final version is assigned on save from the latest version for this label.
          </p>
        </div>
      </div>

      <div className="space-y-2">
        <Label htmlFor="resume-description">Description</Label>
        <Textarea
          id="resume-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          placeholder="Optional notes about this version"
          rows={3}
        />
      </div>

      {mode === "create" && (
        <div className="space-y-2">
          <Label htmlFor="resume-file">
            Resume PDF <span className="text-destructive">*</span>
          </Label>
          <Input
            id="resume-file"
            type="file"
            accept="application/pdf"
            onChange={(event) => setFile(event.target.files?.[0] ?? null)}
          />
          {errors.file && <p className="text-sm text-destructive">{errors.file}</p>}
          {file && (
            <p className="text-xs text-muted-foreground">
              Selected file: {file.name}
            </p>
          )}
        </div>
      )}

      {mode === "edit" && (
        <div className="rounded-md border border-dashed p-3">
          <p className="text-sm text-muted-foreground">
            PDF replacement is not part of this rollout; edit currently updates metadata/text fields only.
          </p>
        </div>
      )}

      <div className="space-y-2">
        <div className="flex items-center justify-between">
          <Label htmlFor="resume-extracted-text">Extracted Text</Label>
          <Button
            type="button"
            variant="outline"
            size="sm"
            disabled={!canUseAiPrefill}
            onClick={() => toast.info("AI extract is coming soon")}
          >
            <Sparkles className="mr-2 h-4 w-4" />
            AI Extract
          </Button>
        </div>
        {!canUseAiPrefill && (
          <p className="text-xs text-muted-foreground">
            Select a PDF file to enable AI extraction.
          </p>
        )}
        <Textarea
          id="resume-extracted-text"
          value={extractedText}
          onChange={(event) => setExtractedText(event.target.value)}
          placeholder="Paste or edit extracted text"
          className="min-h-[140px]"
        />
      </div>

      <StructuredContentEditor
        value={structuredContent}
        onChange={setStructuredContent}
        onValidityChange={setStructuredContentIsValid}
      />

      <div className="flex justify-end gap-2 pt-2">
        <Button type="button" variant="outline" onClick={onCancel} disabled={isSubmitting}>
          Cancel
        </Button>
        <Button type="submit" disabled={isSubmitDisabled}>
          {mode === "create" ? (
            <>
              <Upload className="mr-2 h-4 w-4" />
              {isSubmitting ? "Saving..." : "Add Resume"}
            </>
          ) : (
            isSubmitting ? "Saving..." : "Save Changes"
          )}
        </Button>
      </div>
    </form>
  );
}

