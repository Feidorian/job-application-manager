"use client";

import { create } from "zustand";
import { createJSONStorage, persist } from "zustand/middleware";
import { immer } from "zustand/middleware/immer";

interface UiPreferencesStoreState {
  sidebarCollapsed: boolean;
  setSidebarCollapsed: (sidebarCollapsed: boolean) => void;
  toggleSidebarCollapsed: () => void;
}

const STORAGE_KEY = "jam-ui-preferences-store";

export const useUiPreferencesStore = create<UiPreferencesStoreState>()(
  persist(
    immer((set) => ({
      sidebarCollapsed: false,
      setSidebarCollapsed: (sidebarCollapsed) =>
        set((state) => {
          state.sidebarCollapsed = sidebarCollapsed;
        }),
      toggleSidebarCollapsed: () =>
        set((state) => {
          state.sidebarCollapsed = !state.sidebarCollapsed;
        }),
    })),
    {
      name: STORAGE_KEY,
      storage: createJSONStorage(() => localStorage),
      partialize: (state) => ({
        sidebarCollapsed: state.sidebarCollapsed,
      }),
    }
  )
);

