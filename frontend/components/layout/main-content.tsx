"use client";

import { ReactNode } from "react";
import { cn } from "@/lib/utils";
import { useUiPreferencesStore } from "@/state/ui-preferences-store";

interface MainContentProps {
  children: ReactNode;
}

export function MainContent({ children }: MainContentProps) {
  const isCollapsed = useUiPreferencesStore((state) => state.sidebarCollapsed);

  return (
    <main
      className={cn(
        "flex-1 flex flex-col overflow-hidden transition-all duration-300 ease-in-out",
        isCollapsed ? "pl-16" : "pl-64"
      )}
    >
      {children}
    </main>
  );
}

