"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/badge";
import { Label } from "@/components/ui/label";
import { Textarea } from "@/components/ui/textarea";

interface StructuredContentEditorProps {
  value: Record<string, unknown> | null;
  onChange: (value: Record<string, unknown> | null) => void;
  onValidityChange?: (isValid: boolean) => void;
}

export function StructuredContentEditor({
  value,
  onChange,
  onValidityChange,
}: StructuredContentEditorProps) {
  const [isValid, setIsValid] = useState(true);
  const [rawJson, setRawJson] = useState(() =>
    value ? JSON.stringify(value, null, 2) : ""
  );
  const [jsonError, setJsonError] = useState<string | null>(null);

  const handleRawJsonChange = (nextRawJson: string) => {
    setRawJson(nextRawJson);
    const trimmed = nextRawJson.trim();

    if (!trimmed) {
      onChange(null);
      setIsValid(true);
      setJsonError(null);
      onValidityChange?.(true);
      return;
    }

    try {
      const parsed = JSON.parse(nextRawJson) as unknown;
      if (typeof parsed !== "object" || parsed === null || Array.isArray(parsed)) {
        setIsValid(false);
        setJsonError("Structured content must be a JSON object.");
        onValidityChange?.(false);
        return;
      }

      onChange(parsed as Record<string, unknown>);
      setIsValid(true);
      setJsonError(null);
      onValidityChange?.(true);
    } catch {
      setIsValid(false);
      setJsonError("Invalid JSON. Please fix syntax before parsing.");
      onValidityChange?.(false);
    }
  };

  return (
    <div className="space-y-2">
      <div className="flex items-center justify-between">
        <Label className="text-sm font-medium">Structured Content</Label>
        {isValid ? (
          <Badge className="bg-green-500/10 text-green-700 border border-green-500/30 dark:text-green-400">
            Valid JSON
          </Badge>
        ) : (
          <Badge className="bg-red-500/10 text-red-700 border border-red-500/30 dark:text-red-400">
            Invalid JSON
          </Badge>
        )}
      </div>

      <Textarea
        value={rawJson}
        onChange={(event) => handleRawJsonChange(event.target.value)}
        placeholder='{"summary":"...", "skills":["React","TypeScript"]}'
        className="min-h-[180px] font-mono text-xs"
      />
      {jsonError && <p className="text-sm text-destructive">{jsonError}</p>}
    </div>
  );
}

