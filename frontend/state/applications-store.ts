"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";

export type ApplicationsViewMode = "table" | "kanban";
export type ApplicationsDateFilter = "all" | "today" | "this_week";
export type ApplicationsSortField =
  | "company"
  | "position"
  | "status"
  | "location"
  | "applied_at"
  | "source";
export type ApplicationsSortDirection = "asc" | "desc";

interface ApplicationsStoreState {
  viewMode: ApplicationsViewMode;
  searchQuery: string;
  dateFilter: ApplicationsDateFilter;
  showDeleted: boolean;
  statusFilter: string;
  sortField: ApplicationsSortField;
  sortDirection: ApplicationsSortDirection;

  setViewMode: (viewMode: ApplicationsViewMode) => void;
  setSearchQuery: (searchQuery: string) => void;
  setDateFilter: (dateFilter: ApplicationsDateFilter) => void;
  setShowDeleted: (showDeleted: boolean) => void;
  setStatusFilter: (statusFilter: string) => void;
  setSortField: (sortField: ApplicationsSortField) => void;
  setSortDirection: (sortDirection: ApplicationsSortDirection) => void;
  handleSort: (field: ApplicationsSortField) => void;
  resetFilters: () => void;
}

const STORAGE_KEY = "jam-applications-store";

export const useApplicationsStore = create<ApplicationsStoreState>()(
  persist(
    immer((set, get) => ({
      viewMode: "table",
      searchQuery: "",
      dateFilter: "all",
      showDeleted: false,
      statusFilter: "all",
      sortField: "applied_at",
      sortDirection: "desc",
      setViewMode: (viewMode) =>
        set((state) => {
          state.viewMode = viewMode;
        }),
      setSearchQuery: (searchQuery) =>
        set((state) => {
          state.searchQuery = searchQuery;
        }),
      setDateFilter: (dateFilter) =>
        set((state) => {
          state.dateFilter = dateFilter;
        }),
      setShowDeleted: (showDeleted) =>
        set((state) => {
          state.showDeleted = showDeleted;
        }),
      setStatusFilter: (statusFilter) =>
        set((state) => {
          state.statusFilter = statusFilter;
        }),
      setSortField: (sortField) =>
        set((state) => {
          state.sortField = sortField;
        }),
      setSortDirection: (sortDirection) =>
        set((state) => {
          state.sortDirection = sortDirection;
        }),
      handleSort: (field) => {
        const { sortField, sortDirection } = get();
        if (sortField === field) {
          set((state) => {
            state.sortDirection = sortDirection === "asc" ? "desc" : "asc";
          });
          return;
        }
        set((state) => {
          state.sortField = field;
          state.sortDirection = field === "applied_at" ? "desc" : "asc";
        });
      },
      resetFilters: () =>
        set((state) => {
          state.searchQuery = "";
          state.dateFilter = "all";
          state.showDeleted = false;
          state.statusFilter = "all";
          state.sortField = "applied_at";
          state.sortDirection = "desc";
        }),
    })),
    {
      name: STORAGE_KEY,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        viewMode: state.viewMode,
        searchQuery: state.searchQuery,
        dateFilter: state.dateFilter,
        showDeleted: state.showDeleted,
        statusFilter: state.statusFilter,
        sortField: state.sortField,
        sortDirection: state.sortDirection,
      }),
    }
  )
);

