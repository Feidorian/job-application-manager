"use client";

import { Table, LayoutGrid } from "lucide-react";
import { Header } from "@/components/layout/header";
import { ApplicationsTable } from "@/components/applications/applications-table";
import { KanbanBoard } from "@/components/applications/kanban-board";
import { Button } from "@/components/ui/button";
import { useApplicationsStore } from "@/state/applications-store";

export default function ApplicationsPage() {
  const viewMode = useApplicationsStore((state) => state.viewMode);
  const setViewMode = useApplicationsStore((state) => state.setViewMode);

  return (
    <div className="flex flex-col h-full overflow-hidden">
      <Header
        title="Applications"
        description="Manage all your job applications"
      >
        <div className="flex items-center gap-1 bg-muted rounded-lg p-1">
          <Button
            variant={viewMode === "table" ? "default" : "ghost"}
            size="sm"
            onClick={() => setViewMode("table")}
            className="gap-2"
          >
            <Table className="h-4 w-4" />
            Table
          </Button>
          <Button
            variant={viewMode === "kanban" ? "default" : "ghost"}
            size="sm"
            onClick={() => setViewMode("kanban")}
            className="gap-2"
          >
            <LayoutGrid className="h-4 w-4" />
            Kanban
          </Button>
        </div>
      </Header>
      <div className={viewMode === "table" ? "flex-1 overflow-auto p-8" : "flex-1 overflow-hidden"}>
        {viewMode === "table" ? <ApplicationsTable /> : <KanbanBoard />}
      </div>
    </div>
  );
}

