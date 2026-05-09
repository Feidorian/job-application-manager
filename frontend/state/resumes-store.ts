"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";

import type { Resume } from "@/lib/types";

export interface ResumeGroup {
  label: string;
  resumes: Resume[];
  totalCount: number;
  matchedCount: number;
}

type ResumeFormMode = "create" | "edit" | null;

interface ResumesStoreState {
  resumes: Resume[];
  searchQuery: string;
  selectedLabelFilter: string;
  expandedGroups: Record<string, boolean>;
  selectedResumeId: number | null;
  formMode: ResumeFormMode;

  setResumes: (resumes: Resume[]) => void;
  setSearchQuery: (query: string) => void;
  setSelectedLabelFilter: (label: string) => void;
  toggleGroupExpanded: (label: string) => void;
  setGroupExpanded: (label: string, expanded: boolean) => void;
  setSelectedResumeId: (resumeId: number | null) => void;
  setFormMode: (mode: ResumeFormMode) => void;
  clearUiState: () => void;
  getNextVersionForLabel: (label: string) => number;
}

const normalize = (value: string) => value.trim().toLowerCase();

const sortedResumes = (resumes: Resume[]) =>
  [...resumes].sort((a, b) => {
    if (b.version !== a.version) {
      return b.version - a.version;
    }
    return (b.updated_at ?? "").localeCompare(a.updated_at ?? "");
  });

const buildGroups = (resumes: Resume[]) => {
  const groups = new Map<string, Resume[]>();
  for (const resume of resumes) {
    const current = groups.get(resume.label) ?? [];
    current.push(resume);
    groups.set(resume.label, current);
  }

  return [...groups.entries()]
    .sort(([a], [b]) => a.localeCompare(b))
    .map(([label, groupResumes]) => ({
      label,
      resumes: sortedResumes(groupResumes),
    }));
};

const resumeContainsQuery = (resume: Resume, query: string) => {
  const normalizedQuery = normalize(query);
  const structuredContentText = resume.structured_content
    ? JSON.stringify(resume.structured_content)
    : "";

  const searchable = [
    resume.label,
    String(resume.version),
    resume.description ?? "",
    resume.extracted_text ?? "",
    structuredContentText,
  ]
    .join(" ")
    .toLowerCase();

  return searchable.includes(normalizedQuery);
};

export const getAvailableLabels = (resumes: Resume[]): string[] => {
  const labels = new Set(resumes.map((resume) => resume.label));
  return [...labels].sort((a, b) => a.localeCompare(b));
};

export const getVisibleGroups = (
  resumes: Resume[],
  searchQuery: string,
  selectedLabelFilter: string
): ResumeGroup[] => {
  const query = searchQuery.trim();
  const selectedLabel = selectedLabelFilter;
  const groups = buildGroups(resumes);

  const labelFiltered = groups.filter((group) => {
    if (!selectedLabel || selectedLabel === "all") {
      return true;
    }
    return normalize(group.label) === normalize(selectedLabel);
  });

  if (!query) {
    return labelFiltered.map((group) => ({
      label: group.label,
      resumes: group.resumes,
      totalCount: group.resumes.length,
      matchedCount: group.resumes.length,
    }));
  }

  return labelFiltered
    .map((group) => {
      const groupMatches = normalize(group.label).includes(normalize(query));
      const childMatches = group.resumes.filter((resume) =>
        resumeContainsQuery(resume, query)
      );

      if (!groupMatches && childMatches.length === 0) {
        return null;
      }

      return {
        label: group.label,
        resumes: childMatches,
        totalCount: group.resumes.length,
        matchedCount: childMatches.length,
      };
    })
    .filter((group): group is ResumeGroup => group !== null);
};

export const selectAvailableLabels = (state: ResumesStoreState): string[] =>
  getAvailableLabels(state.resumes);

export const selectVisibleGroups = (state: ResumesStoreState): ResumeGroup[] =>
  getVisibleGroups(state.resumes, state.searchQuery, state.selectedLabelFilter);

export const useResumesStore = create<ResumesStoreState>()(
  persist(
    immer((set, get) => ({
        resumes: [],
        searchQuery: "",
        selectedLabelFilter: "all",
        expandedGroups: {},
        selectedResumeId: null,
        formMode: null,

        setResumes: (resumes) =>
          set((state) => {
            if (state.resumes === resumes) {
              return;
            }
            state.resumes = resumes;
          }),
        setSearchQuery: (searchQuery) =>
          set((state) => {
            state.searchQuery = searchQuery;
          }),
        setSelectedLabelFilter: (selectedLabelFilter) =>
          set((state) => {
            state.selectedLabelFilter = selectedLabelFilter;
          }),
        toggleGroupExpanded: (label) =>
          set((state) => {
            state.expandedGroups[label] = !state.expandedGroups[label];
          }),
        setGroupExpanded: (label, expanded) =>
          set((state) => {
            state.expandedGroups[label] = expanded;
          }),
        setSelectedResumeId: (selectedResumeId) =>
          set((state) => {
            state.selectedResumeId = selectedResumeId;
          }),
        setFormMode: (formMode) =>
          set((state) => {
            state.formMode = formMode;
          }),
        clearUiState: () =>
          set((state) => {
            state.searchQuery = "";
            state.selectedLabelFilter = "all";
            state.selectedResumeId = null;
            state.formMode = null;
          }),
        getNextVersionForLabel: (label) => {
          const normalizedLabel = normalize(label);
          if (!normalizedLabel) {
            return 1;
          }

          const matches = get().resumes.filter(
            (resume) => normalize(resume.label) === normalizedLabel
          );

          if (matches.length === 0) {
            return 1;
          }

          return Math.max(...matches.map((resume) => resume.version)) + 1;
        },
      })),
    {
      name: "jam-resumes-store",
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        searchQuery: state.searchQuery,
        selectedLabelFilter: state.selectedLabelFilter,
        expandedGroups: state.expandedGroups,
        selectedResumeId: state.selectedResumeId,
        formMode: state.formMode,
      }),
    }
  )
);

