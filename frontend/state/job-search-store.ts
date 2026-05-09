"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";
import type { QueryClient } from "@tanstack/react-query";
import { toast } from "sonner";

import { jobSearchApi } from "@/lib/api";
import {
  DEFAULT_ENABLED_SOURCES,
} from "@/lib/constants/job-sources";
import {
  DEFAULT_FILTERS,
  type FilterState,
} from "@/components/job-search";

export interface SearchProgress {
  keyword: string;
  location: string;
  site?: string;
  progress: number;
  total: number;
  found: number;
  elapsedMs?: number;
  etaMs?: number;
}

export interface AnalysisProgress {
  current: number;
  total: number;
  jobTitle?: string;
  elapsedMs?: number;
  etaMs?: number;
}

export type JobSortField =
  | "title"
  | "company"
  | "location"
  | "date_posted"
  | "site_source"
  | "salary"
  | "llm_score"
  | "last_seen_at";

export type JobSortDirection = "asc" | "desc";

interface JobSearchPersistedState {
  searchQuery: string;
  sortField: JobSortField;
  sortDirection: JobSortDirection;
  filters: FilterState;
  enabledSources: string[];
  analyzeCount: number;
  analyzeAll: boolean;
  currentPage: number;
  searchOffset: number;
  offsetFilter: number | "all";
}

interface JobSearchTransientState {
  isSearching: boolean;
  searchProgress: SearchProgress | null;
  isAnalyzing: boolean;
  analysisProgress: AnalysisProgress | null;
  queuedJobIds: Set<number>;
  analyzingJobId: number | null;
  expandedJobId: number | null;
  selectedJobIds: Set<number>;
  clearDialogOpen: boolean;
  clearConfirmText: string;
  clearAnalysisDialogOpen: boolean;
  clearAnalysisConfirmText: string;
}

interface JobSearchActions {
  setSearchQuery: (searchQuery: string) => void;
  setSortField: (sortField: JobSortField) => void;
  setSortDirection: (sortDirection: JobSortDirection) => void;
  setAnalyzeCount: (analyzeCount: number) => void;
  setAnalyzeAll: (analyzeAll: boolean) => void;
  setCurrentPage: (currentPage: number) => void;
  setSearchOffset: (searchOffset: number) => void;
  setOffsetFilter: (offsetFilter: number | "all") => void;
  toggleSource: (sourceId: string, enabled: boolean) => void;
  setEnabledSources: (enabledSources: string[]) => void;
  updateFilter: <K extends keyof FilterState>(
    category: K,
    option: keyof FilterState[K],
    value: boolean
  ) => void;
  selectAllFilters: () => void;
  setExpandedJobId: (expandedJobId: number | null) => void;
  toggleExpandedJob: (jobId: number | null | undefined) => void;
  setSelectedJobIds: (selectedJobIds: Set<number>) => void;
  toggleJobSelection: (jobId: number) => void;
  toggleSelectAllOnPage: (pageJobIds: number[]) => void;
  clearSelection: () => void;
  setClearDialogOpen: (clearDialogOpen: boolean) => void;
  setClearConfirmText: (clearConfirmText: string) => void;
  setClearAnalysisDialogOpen: (clearAnalysisDialogOpen: boolean) => void;
  setClearAnalysisConfirmText: (clearAnalysisConfirmText: string) => void;
  isJobInQueue: (jobId: number | null | undefined) => boolean;
  handleSearch: (
    queryClient: QueryClient,
    options?: { sites?: string[]; offset?: number }
  ) => Promise<void>;
  runAnalysis: (
    queryClient: QueryClient,
    options: { limit?: number; jobIds?: number[] }
  ) => Promise<void>;
  handleSearchAndAnalyze: (
    queryClient: QueryClient,
    options?: { sites?: string[]; offset?: number }
  ) => Promise<void>;
}

export interface JobSearchStoreState
  extends JobSearchPersistedState,
    JobSearchTransientState,
    JobSearchActions {}

const STORAGE_KEY = "jam-job-search-store";

const mergeFilters = (value: unknown): FilterState => {
  if (!value || typeof value !== "object") {
    return DEFAULT_FILTERS;
  }

  const parsed = value as Partial<FilterState>;
  return {
    ...DEFAULT_FILTERS,
    ...parsed,
    analysisStatus: {
      ...DEFAULT_FILTERS.analysisStatus,
      ...(parsed.analysisStatus ?? {}),
    },
    applicationStatus: {
      ...DEFAULT_FILTERS.applicationStatus,
      ...(parsed.applicationStatus ?? {}),
    },
    appliedCompany: {
      ...DEFAULT_FILTERS.appliedCompany,
      ...(parsed.appliedCompany ?? {}),
    },
    visibility: {
      ...DEFAULT_FILTERS.visibility,
      ...(parsed.visibility ?? {}),
    },
    matchQuality: {
      ...DEFAULT_FILTERS.matchQuality,
      ...(parsed.matchQuality ?? {}),
    },
    description: {
      ...DEFAULT_FILTERS.description,
      ...(parsed.description ?? {}),
    },
  };
};

const initialPersistedState: JobSearchPersistedState = {
  searchQuery: "",
  sortField: "llm_score",
  sortDirection: "desc",
  filters: DEFAULT_FILTERS,
  enabledSources: [...DEFAULT_ENABLED_SOURCES],
  analyzeCount: 20,
  analyzeAll: false,
  currentPage: 1,
  searchOffset: 0,
  offsetFilter: "all",
};

const initialTransientState: JobSearchTransientState = {
  isSearching: false,
  searchProgress: null,
  isAnalyzing: false,
  analysisProgress: null,
  queuedJobIds: new Set<number>(),
  analyzingJobId: null,
  expandedJobId: null,
  selectedJobIds: new Set<number>(),
  clearDialogOpen: false,
  clearConfirmText: "",
  clearAnalysisDialogOpen: false,
  clearAnalysisConfirmText: "",
};

export const useJobSearchStore = create<JobSearchStoreState>()(
  persist(
    immer((set, get) => ({
      ...initialPersistedState,
      ...initialTransientState,
      setSearchQuery: (searchQuery) => set({ searchQuery, currentPage: 1 }),
      setSortField: (sortField) => set({ sortField }),
      setSortDirection: (sortDirection) => set({ sortDirection }),
      setAnalyzeCount: (analyzeCount) => set({ analyzeCount }),
      setAnalyzeAll: (analyzeAll) => set({ analyzeAll }),
      setCurrentPage: (currentPage) => set({ currentPage }),
      setSearchOffset: (searchOffset) => set({ searchOffset }),
      setOffsetFilter: (offsetFilter) => set({ offsetFilter, currentPage: 1 }),
      toggleSource: (sourceId, enabled) =>
        set((state) => {
          const nextSet = new Set(state.enabledSources);
          if (enabled) {
            nextSet.add(sourceId);
          } else {
            nextSet.delete(sourceId);
          }
          return {
            enabledSources: [...nextSet],
            currentPage: 1,
          };
        }),
      setEnabledSources: (enabledSources) =>
        set({ enabledSources, currentPage: 1 }),
      updateFilter: (category, option, value) =>
        set((state) => ({
          filters: {
            ...state.filters,
            [category]: {
              ...state.filters[category],
              [option]: value,
            },
          },
          currentPage: 1,
        })),
      selectAllFilters: () =>
        set({
          filters: {
            analysisStatus: { analyzed: true, unanalyzed: true },
            applicationStatus: { applied: true, unapplied: true },
            appliedCompany: { applied: true, notApplied: true },
            visibility: { visible: true, hidden: true },
            matchQuality: {
              good: true,
              moderate: true,
              poor: true,
              mismatch: true,
            },
            description: { hasDescription: true, noDescription: true },
          },
          currentPage: 1,
        }),
      setExpandedJobId: (expandedJobId) => set({ expandedJobId }),
      toggleExpandedJob: (jobId) => {
        if (jobId === null || jobId === undefined) {
          return;
        }
        set((state) => ({
          expandedJobId: state.expandedJobId === jobId ? null : jobId,
        }));
      },
      setSelectedJobIds: (selectedJobIds) => set({ selectedJobIds }),
      toggleJobSelection: (jobId) =>
        set((state) => {
          const next = new Set(state.selectedJobIds);
          if (next.has(jobId)) {
            next.delete(jobId);
          } else {
            next.add(jobId);
          }
          return { selectedJobIds: next };
        }),
      toggleSelectAllOnPage: (pageJobIds) =>
        set((state) => {
          const allOnPageSelected =
            pageJobIds.length > 0 &&
            pageJobIds.every((id) => state.selectedJobIds.has(id));
          const next = new Set(state.selectedJobIds);
          for (const id of pageJobIds) {
            if (allOnPageSelected) {
              next.delete(id);
            } else {
              next.add(id);
            }
          }
          return { selectedJobIds: next };
        }),
      clearSelection: () => set({ selectedJobIds: new Set<number>() }),
      setClearDialogOpen: (clearDialogOpen) => set({ clearDialogOpen }),
      setClearConfirmText: (clearConfirmText) => set({ clearConfirmText }),
      setClearAnalysisDialogOpen: (clearAnalysisDialogOpen) =>
        set({ clearAnalysisDialogOpen }),
      setClearAnalysisConfirmText: (clearAnalysisConfirmText) =>
        set({ clearAnalysisConfirmText }),
      isJobInQueue: (jobId) => {
        if (!jobId) {
          return false;
        }
        const { queuedJobIds, analyzingJobId } = get();
        return queuedJobIds.has(jobId) || analyzingJobId === jobId;
      },
      handleSearch: async (queryClient, options) => {
        set({
          isSearching: true,
          searchProgress: null,
        });
        let totalFound = 0;

        try {
          await jobSearchApi.search(
            { sites: options?.sites, offset: options?.offset },
            (data) => {
              if (data.type === "searching") {
                set((state) => ({
                  searchProgress: {
                    keyword: data.keyword || "",
                    location: data.location || "",
                    site: data.site,
                    progress: data.progress || state.searchProgress?.progress || 0,
                    total: data.total_searches || state.searchProgress?.total || 0,
                    found: totalFound,
                    elapsedMs: data.elapsed_ms,
                    etaMs: state.searchProgress?.etaMs,
                  },
                }));
                return;
              }

              if (data.type === "found") {
                totalFound += data.count || 0;
                set((state) => ({
                  searchProgress: state.searchProgress
                    ? {
                        ...state.searchProgress,
                        found: totalFound,
                        site: data.site,
                        progress: data.progress || state.searchProgress.progress,
                        total: data.total_searches || state.searchProgress.total,
                        elapsedMs: data.elapsed_ms,
                        etaMs: data.eta_ms,
                      }
                    : null,
                }));
                queryClient.invalidateQueries({ queryKey: ["job-search-results"] });
                return;
              }

              if (data.type === "complete") {
                const totalSeconds = data.total_time_ms
                  ? Math.round(data.total_time_ms / 1000)
                  : 0;
                toast.success(
                  `Found ${data.total} jobs (${data.new_jobs} new, ${data.updated_jobs} updated) in ${totalSeconds}s`,
                  {
                    duration: Number.POSITIVE_INFINITY,
                    closeButton: true,
                  }
                );
                queryClient.invalidateQueries({ queryKey: ["job-search-results"] });
                queryClient.invalidateQueries({
                  queryKey: ["job-search-analysis-status"],
                });
                return;
              }

              if (data.type === "error" && data.message) {
                console.error("Search error:", data.message);
              }
            }
          );
        } catch (error) {
          toast.error(
            error instanceof Error ? error.message : "Failed to search jobs"
          );
        } finally {
          set({
            isSearching: false,
            searchProgress: null,
          });
        }
      },
      runAnalysis: async (queryClient, options) => {
        set({
          isAnalyzing: true,
          analysisProgress: null,
        });

        try {
          await jobSearchApi.analyzeJobs(options, (data) => {
            if (data.type === "start" && data.queued_ids) {
              set({
                queuedJobIds: new Set(data.queued_ids),
                analyzingJobId: null,
              });
              return;
            }

            if (data.type === "analyzing") {
              set((state) => {
                const nextQueue = new Set(state.queuedJobIds);
                if (data.job_id) {
                  nextQueue.delete(data.job_id);
                }
                return {
                  queuedJobIds: nextQueue,
                  analyzingJobId: data.job_id || null,
                  analysisProgress: {
                    current: data.current || 0,
                    total: data.total || 0,
                    jobTitle: data.job_title,
                  },
                };
              });
              return;
            }

            if (data.type === "analyzed") {
              set((state) => ({
                analyzingJobId:
                  state.analyzingJobId === data.job_id ? null : state.analyzingJobId,
                analysisProgress: state.analysisProgress
                  ? {
                      ...state.analysisProgress,
                      current: data.completed || state.analysisProgress.current,
                      elapsedMs: data.elapsed_ms,
                      etaMs: data.eta_ms,
                    }
                  : null,
              }));
              queryClient.invalidateQueries({ queryKey: ["job-search-results"] });
              return;
            }

            if (data.type === "complete") {
              const totalSeconds = data.total_time_ms
                ? Math.round(data.total_time_ms / 1000)
                : 0;
              toast.success(`Analyzed ${data.analyzed} jobs in ${totalSeconds}s`);
              queryClient.invalidateQueries({ queryKey: ["job-search-results"] });
              queryClient.invalidateQueries({
                queryKey: ["job-search-analysis-status"],
              });
              return;
            }

            if (data.type === "error") {
              toast.error(data.message || "Analysis error");
            }
          });
        } catch (error) {
          toast.error(error instanceof Error ? error.message : "Analysis failed");
        } finally {
          set({
            isAnalyzing: false,
            analysisProgress: null,
            queuedJobIds: new Set<number>(),
            analyzingJobId: null,
          });
        }
      },
      handleSearchAndAnalyze: async (queryClient, options) => {
        await get().handleSearch(queryClient, options);
        await get().runAnalysis(queryClient, { limit: 0 });
      },
    })),
    {
      name: STORAGE_KEY,
      version: 1,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        searchQuery: state.searchQuery,
        sortField: state.sortField,
        sortDirection: state.sortDirection,
        filters: state.filters,
        enabledSources: state.enabledSources,
        analyzeCount: state.analyzeCount,
        analyzeAll: state.analyzeAll,
        currentPage: state.currentPage,
        searchOffset: state.searchOffset,
        offsetFilter: state.offsetFilter,
      }),
      merge: (persistedState, currentState) => {
        const next =
          (persistedState as Partial<JobSearchPersistedState> | undefined) ?? {};
        return {
          ...currentState,
          ...next,
          filters: mergeFilters(next.filters),
          enabledSources: Array.isArray(next.enabledSources)
            ? next.enabledSources
            : [...DEFAULT_ENABLED_SOURCES],
        };
      },
    }
  )
);

