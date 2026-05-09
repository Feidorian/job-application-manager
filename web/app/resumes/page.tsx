"use client";

import { useEffect, useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ChevronDown, ChevronRight, Eye, ExternalLink, FileText, Pencil, Plus, Trash2 } from "lucide-react";
import { toast } from "sonner";
import { JsonView, allExpanded, defaultStyles } from "react-json-view-lite";
import "react-json-view-lite/dist/index.css";

import { Header } from "@/components/layout/header";
import { ResumeForm, type ResumeFormSubmitPayload } from "@/components/resumes/resume-form";
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Dialog, DialogContent, DialogDescription, DialogHeader, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select";
import { Skeleton } from "@/components/ui/skeleton";
import { Tooltip, TooltipContent, TooltipProvider, TooltipTrigger } from "@/components/ui/tooltip";
import { applicationsApi, resumeApi } from "@/lib/api";
import type { Resume } from "@/lib/types";
import {
  getAvailableLabels,
  getVisibleGroups,
  useResumesStore,
} from "@/state/resumes-store";

export default function ResumesPage() {
  const queryClient = useQueryClient();

  const resumes = useResumesStore((state) => state.resumes);
  const searchQuery = useResumesStore((state) => state.searchQuery);
  const selectedLabelFilter = useResumesStore((state) => state.selectedLabelFilter);
  const expandedGroups = useResumesStore((state) => state.expandedGroups);
  const selectedResumeId = useResumesStore((state) => state.selectedResumeId);
  const formMode = useResumesStore((state) => state.formMode);
  const availableLabels = useMemo(() => getAvailableLabels(resumes), [resumes]);
  const visibleGroups = useMemo(
    () => getVisibleGroups(resumes, searchQuery, selectedLabelFilter),
    [resumes, searchQuery, selectedLabelFilter]
  );

  const setResumes = useResumesStore((state) => state.setResumes);
  const setSearchQuery = useResumesStore((state) => state.setSearchQuery);
  const setSelectedLabelFilter = useResumesStore((state) => state.setSelectedLabelFilter);
  const toggleGroupExpanded = useResumesStore((state) => state.toggleGroupExpanded);
  const setSelectedResumeId = useResumesStore((state) => state.setSelectedResumeId);
  const setFormMode = useResumesStore((state) => state.setFormMode);

  const [deleteTarget, setDeleteTarget] = useState<Resume | null>(null);
  const [viewResumeId, setViewResumeId] = useState<number | null>(null);
  const [isExtractedOpen, setIsExtractedOpen] = useState(true);
  const [isStructuredOpen, setIsStructuredOpen] = useState(true);

  const resumesQuery = useQuery({
    queryKey: ["resumes"],
    queryFn: resumeApi.list,
  });
  const applicationsQuery = useQuery({
    queryKey: ["applications", "resume-usage", { all: true }],
    queryFn: () => applicationsApi.list({ all: true }),
  });
  const viewResumeQuery = useQuery({
    queryKey: ["resume", viewResumeId, "detail"],
    queryFn: () => resumeApi.get(viewResumeId!, true),
    enabled: viewResumeId !== null,
  });

  useEffect(() => {
    const nextResumes = resumesQuery.data?.resumes;
    if (nextResumes) {
      setResumes(nextResumes);
    }
  }, [resumesQuery.data?.resumes, setResumes]);

  const selectedResume = useMemo(
    () => resumes.find((resume) => resume.id === selectedResumeId) ?? null,
    [resumes, selectedResumeId]
  );
  const usageCountsByResumeId = useMemo(() => {
    const counts = new Map<number, number>();
    const applications = applicationsQuery.data?.applications ?? [];

    for (const application of applications) {
      if (application.resume_id === null || application.resume_id === undefined) {
        continue;
      }
      const current = counts.get(application.resume_id) ?? 0;
      counts.set(application.resume_id, current + 1);
    }

    return counts;
  }, [applicationsQuery.data?.applications]);

  const createMutation = useMutation({
    mutationFn: async (payload: ResumeFormSubmitPayload) => {
      if (!payload.file) {
        throw new Error("PDF file is required.");
      }
      return resumeApi.create({
        label: payload.label,
        description: payload.description,
        file: payload.file,
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["resumes"] });
      toast.success("Resume added");
      setFormMode(null);
      setSelectedResumeId(null);
    },
    onError: (error) => {
      toast.error(error.message || "Failed to add resume");
    },
  });

  const updateMutation = useMutation({
    mutationFn: async (payload: ResumeFormSubmitPayload) => {
      if (!selectedResumeId) {
        throw new Error("No resume selected.");
      }
      return resumeApi.update(selectedResumeId, {
        label: payload.label,
        description: payload.description,
      });
    },
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["resumes"] });
      toast.success("Resume updated");
      setFormMode(null);
      setSelectedResumeId(null);
    },
    onError: (error) => {
      toast.error(error.message || "Failed to update resume");
    },
  });

  const deleteMutation = useMutation({
    mutationFn: (resumeId: number) => resumeApi.deleteById(resumeId),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["resumes"] });
      toast.success("Resume deleted");
      setDeleteTarget(null);
      setFormMode(null);
      setSelectedResumeId(null);
    },
    onError: (error) => {
      toast.error(error.message || "Failed to delete resume");
    },
  });

  const handleSubmit = async (payload: ResumeFormSubmitPayload) => {
    if (formMode === "create") {
      await createMutation.mutateAsync(payload);
      return;
    }
    await updateMutation.mutateAsync(payload);
  };

  const openPdfInNewTab = (pdfData: string) => {
    const binaryString = atob(pdfData);
    const bytes = new Uint8Array(binaryString.length);
    for (let i = 0; i < binaryString.length; i += 1) {
      bytes[i] = binaryString.charCodeAt(i);
    }

    const blob = new Blob([bytes], { type: "application/pdf" });
    const objectUrl = URL.createObjectURL(blob);
    window.open(objectUrl, "_blank", "noopener,noreferrer");
    window.setTimeout(() => URL.revokeObjectURL(objectUrl), 60_000);
  };

  return (
    <div className="flex h-full flex-col overflow-hidden">
      <Header title="Resumes" description="Manage resume labels and versions" />

      <div className="flex-1 space-y-6 overflow-auto p-8">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex w-full flex-1 flex-wrap items-center gap-3">
            <Input
              placeholder="Search labels, versions, descriptions, extracted text, structured content..."
              value={searchQuery}
              onChange={(event) => setSearchQuery(event.target.value)}
              className="min-w-[260px] flex-1"
            />
            <Select
              value={selectedLabelFilter}
              onValueChange={(value) => setSelectedLabelFilter(value)}
            >
              <SelectTrigger className="w-[220px]">
                <SelectValue placeholder="Filter by label" />
              </SelectTrigger>
              <SelectContent>
                <SelectItem value="all">All labels</SelectItem>
                {availableLabels.map((label) => (
                  <SelectItem key={label} value={label}>
                    {label}
                  </SelectItem>
                ))}
              </SelectContent>
            </Select>
          </div>

          <Button
            onClick={() => {
              setSelectedResumeId(null);
              setFormMode("create");
            }}
          >
            <Plus className="mr-2 h-4 w-4" />
            Add Resume
          </Button>
        </div>

        <Card>
          <CardHeader>
            <CardTitle className="flex items-center gap-2">
              <FileText className="h-5 w-5" />
              Resume Library
            </CardTitle>
            <CardDescription>
              Grouped by label with version history. Search matches work even when groups are collapsed.
            </CardDescription>
          </CardHeader>
          <CardContent className="space-y-3">
            <TooltipProvider>
              {resumesQuery.isLoading ? (
              <div className="space-y-2">
                {[...Array(4)].map((_, index) => (
                  <Skeleton key={index} className="h-20 w-full" />
                ))}
              </div>
            ) : resumes.length === 0 ? (
              <p className="py-10 text-center text-sm text-muted-foreground">
                No resumes yet. Add your first resume to get started.
              </p>
            ) : visibleGroups.length === 0 ? (
              <p className="py-10 text-center text-sm text-muted-foreground">
                No resumes match your current filters.
              </p>
            ) : (
              visibleGroups.map((group) => {
                const isExpanded = expandedGroups[group.label] ?? false;
                return (
                  <div key={group.label} className="rounded-md border">
                    <button
                      type="button"
                      onClick={() => toggleGroupExpanded(group.label)}
                      className="flex w-full items-center justify-between p-3 text-left hover:bg-muted/50"
                    >
                      <div className="flex items-center gap-2">
                        {isExpanded ? (
                          <ChevronDown className="h-4 w-4 text-muted-foreground" />
                        ) : (
                          <ChevronRight className="h-4 w-4 text-muted-foreground" />
                        )}
                        <span className="font-medium">{group.label}</span>
                        <Badge variant="secondary">
                          {group.totalCount} version{group.totalCount === 1 ? "" : "s"}
                        </Badge>
                        {!!searchQuery.trim() && (
                          <Badge variant="outline">
                            {group.matchedCount} match{group.matchedCount === 1 ? "" : "es"}
                          </Badge>
                        )}
                      </div>
                    </button>

                    {isExpanded && (
                      <div className="space-y-2 border-t p-3">
                        {group.resumes.length === 0 ? (
                          <p className="text-sm text-muted-foreground">
                            No child versions matched this search.
                          </p>
                        ) : (
                          group.resumes.map((resume) => {
                            const usageCount = usageCountsByResumeId.get(resume.id) ?? 0;
                            const isReferencedByApplication = usageCount > 0;

                            return (
                              <div
                                key={resume.id}
                                className="flex flex-wrap items-start justify-between gap-3 rounded-md border p-3"
                              >
                              <div className="space-y-1">
                                <div className="flex items-center gap-2">
                                  <p className="font-medium">
                                    {resume.label} v{resume.version}
                                  </p>
                                  <Badge variant="outline">#{resume.id}</Badge>
                                  <Badge variant="secondary">
                                    {usageCount} app
                                    {usageCount === 1 ? "" : "s"}
                                  </Badge>
                                </div>
                                <p className="text-sm text-muted-foreground">
                                  {resume.description || "No description"}
                                </p>
                                <p className="text-xs text-muted-foreground">
                                  Updated{" "}
                                  {resume.updated_at
                                    ? new Date(resume.updated_at).toLocaleString()
                                    : "unknown"}
                                </p>
                              </div>

                              <div className="flex items-center gap-2">
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => {
                                    setViewResumeId(resume.id);
                                    setIsExtractedOpen(true);
                                    setIsStructuredOpen(true);
                                  }}
                                >
                                  <Eye className="mr-2 h-4 w-4" />
                                  View
                                </Button>
                                <Button
                                  variant="outline"
                                  size="sm"
                                  onClick={() => {
                                    setSelectedResumeId(resume.id);
                                    setFormMode("edit");
                                  }}
                                >
                                  <Pencil className="mr-2 h-4 w-4" />
                                  Edit
                                </Button>
                                {isReferencedByApplication ? (
                                  <Tooltip>
                                    <TooltipTrigger asChild>
                                      <span className="inline-flex">
                                        <Button variant="outline" size="sm" disabled>
                                          <Trash2 className="mr-2 h-4 w-4 text-destructive" />
                                          Delete
                                        </Button>
                                      </span>
                                    </TooltipTrigger>
                                    <TooltipContent>
                                      <p>Referenced by an application</p>
                                    </TooltipContent>
                                  </Tooltip>
                                ) : (
                                  <Button
                                    variant="outline"
                                    size="sm"
                                    onClick={() => setDeleteTarget(resume)}
                                  >
                                    <Trash2 className="mr-2 h-4 w-4 text-destructive" />
                                    Delete
                                  </Button>
                                )}
                              </div>
                            </div>
                            );
                          })
                        )}
                      </div>
                    )}
                  </div>
                );
              })
              )}
            </TooltipProvider>
          </CardContent>
        </Card>
      </div>

      <Dialog
        open={formMode === "create" || formMode === "edit"}
        onOpenChange={(open) => {
          if (!open) {
            setFormMode(null);
            setSelectedResumeId(null);
          }
        }}
      >
        <DialogContent className="max-h-[90vh] overflow-auto sm:max-w-3xl">
          <DialogHeader>
            <DialogTitle>{formMode === "create" ? "Add Resume" : "Edit Resume"}</DialogTitle>
            <DialogDescription>
              Manage label/version metadata and draft content fields for this resume.
            </DialogDescription>
          </DialogHeader>

          <ResumeForm
            key={`${formMode}-${selectedResumeId ?? "new"}`}
            mode={formMode === "create" ? "create" : "edit"}
            existingLabels={availableLabels}
            existingResumes={resumes}
            initialResume={selectedResume}
            isSubmitting={createMutation.isPending || updateMutation.isPending}
            onCancel={() => {
              setFormMode(null);
              setSelectedResumeId(null);
            }}
            onSubmit={handleSubmit}
          />
        </DialogContent>
      </Dialog>

      <AlertDialog open={!!deleteTarget} onOpenChange={() => setDeleteTarget(null)}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Delete Resume</AlertDialogTitle>
            <AlertDialogDescription>
              This will delete <strong>{deleteTarget?.label}</strong> v{deleteTarget?.version}.{" "}
              If applications reference this resume, backend delete protection will block it.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel disabled={deleteMutation.isPending}>Cancel</AlertDialogCancel>
            <AlertDialogAction
              disabled={deleteMutation.isPending || !deleteTarget}
              onClick={() => {
                if (deleteTarget) {
                  deleteMutation.mutate(deleteTarget.id);
                }
              }}
            >
              {deleteMutation.isPending ? "Deleting..." : "Delete"}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <Dialog open={viewResumeId !== null} onOpenChange={(open) => !open && setViewResumeId(null)}>
        <DialogContent className="max-h-[90vh] overflow-auto sm:max-w-4xl">
          <DialogHeader>
            <DialogTitle>Resume Details</DialogTitle>
            <DialogDescription>
              Full resume data, including extracted and structured content.
            </DialogDescription>
          </DialogHeader>

          {viewResumeQuery.isLoading ? (
            <div className="space-y-2">
              <Skeleton className="h-6 w-2/3" />
              <Skeleton className="h-40 w-full" />
              <Skeleton className="h-80 w-full" />
            </div>
          ) : viewResumeQuery.data ? (
            <div className="space-y-4">
              <div className="space-y-2">
                <div className="flex items-center justify-between">
                  <p className="text-sm font-medium">PDF Preview</p>
                  {viewResumeQuery.data.pdf_data && (
                    <Button
                      variant="outline"
                      size="sm"
                      onClick={() => openPdfInNewTab(viewResumeQuery.data!.pdf_data!)}
                    >
                      <ExternalLink className="mr-2 h-4 w-4" />
                      Open in New Tab
                    </Button>
                  )}
                </div>
                {viewResumeQuery.data.pdf_data ? (
                  <iframe
                    title={`Resume PDF ${viewResumeQuery.data.id}`}
                    src={`data:application/pdf;base64,${viewResumeQuery.data.pdf_data}`}
                    className="h-[500px] w-full rounded-md border"
                  />
                ) : (
                  <p className="text-sm text-muted-foreground">PDF data unavailable.</p>
                )}
              </div>

              <div className="grid gap-3 md:grid-cols-2">
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Label</p>
                  <p className="font-medium">{viewResumeQuery.data.label}</p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Version</p>
                  <p className="font-medium">{viewResumeQuery.data.version}</p>
                </div>
                <div className="rounded-md border p-3 md:col-span-2">
                  <p className="text-xs text-muted-foreground">Description</p>
                  <p className="font-medium">{viewResumeQuery.data.description || "No description"}</p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Created At</p>
                  <p className="font-medium">
                    {viewResumeQuery.data.created_at
                      ? new Date(viewResumeQuery.data.created_at).toLocaleString()
                      : "Unknown"}
                  </p>
                </div>
                <div className="rounded-md border p-3">
                  <p className="text-xs text-muted-foreground">Updated At</p>
                  <p className="font-medium">
                    {viewResumeQuery.data.updated_at
                      ? new Date(viewResumeQuery.data.updated_at).toLocaleString()
                      : "Unknown"}
                  </p>
                </div>
              </div>

              <div className="rounded-md border">
                <button
                  type="button"
                  onClick={() => setIsExtractedOpen((prev) => !prev)}
                  className="flex w-full items-center justify-between p-3 text-left text-sm font-medium hover:bg-muted/50"
                >
                  <span>Extracted Text</span>
                  <ChevronDown
                    className={`h-4 w-4 text-muted-foreground transition-transform ${
                      isExtractedOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {isExtractedOpen && (
                  <div className="border-t p-3">
                    <div className="max-h-60 overflow-auto rounded-md border bg-muted/20 p-3">
                      <pre className="whitespace-pre-wrap text-xs">
                        {viewResumeQuery.data.extracted_text || "No extracted text"}
                      </pre>
                    </div>
                  </div>
                )}
              </div>

              <div className="rounded-md border">
                <button
                  type="button"
                  onClick={() => setIsStructuredOpen((prev) => !prev)}
                  className="flex w-full items-center justify-between p-3 text-left text-sm font-medium hover:bg-muted/50"
                >
                  <span>Structured Content</span>
                  <ChevronDown
                    className={`h-4 w-4 text-muted-foreground transition-transform ${
                      isStructuredOpen ? "rotate-180" : ""
                    }`}
                  />
                </button>
                {isStructuredOpen && (
                  <div className="border-t p-3">
                    <div className="max-h-72 overflow-auto rounded-md border bg-muted/20 p-3">
                      {viewResumeQuery.data.structured_content ? (
                        <JsonView
                          data={viewResumeQuery.data.structured_content}
                          shouldExpandNode={allExpanded}
                          style={defaultStyles}
                        />
                      ) : (
                        <p className="text-sm text-muted-foreground">No structured content</p>
                      )}
                    </div>
                  </div>
                )}
              </div>
            </div>
          ) : (
            <p className="text-sm text-muted-foreground">Unable to load resume details.</p>
          )}
        </DialogContent>
      </Dialog>
    </div>
  );
}

