import React from "react";
import { render, screen, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { DashboardPage } from "../pages/DashboardPage";
import { AppShell } from "../components/layout/AppShell";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import * as apiModule from "../services/api";

describe("Dashboard & AppShell UI Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders dashboard metrics, empty state and upcoming phase cards", async () => {
    vi.spyOn(apiModule.api, "get").mockResolvedValue([]);

    render(
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <AppShell>
              <DashboardPage />
            </AppShell>
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    );

    // Branding in sidebar
    expect(screen.getByText("CodeMentor")).toBeInTheDocument();

    // Metrics
    expect(screen.getByText("Active Projects")).toBeInTheDocument();
    expect(screen.getByText("Cataloged Files")).toBeInTheDocument();
    expect(screen.getByText("AST Symbols")).toBeInTheDocument();
    expect(screen.getByText("Vector Chunks")).toBeInTheDocument();

    // Empty state when no projects
    await waitFor(() => {
      expect(screen.getByText("No repositories imported yet")).toBeInTheDocument();
    });

    // Upcoming roadmap items
    expect(screen.getByText("Tree-sitter AST & Vector Indexing")).toBeInTheDocument();
  });

  it("renders imported project cards when repositories exist", async () => {
    const mockProjects = [
      {
        id: "proj-1",
        name: "test-fastapi-service",
        description: "A fast API demo",
        source_type: "GITHUB",
        branch: "main",
        status: "READY",
        total_files: 14,
        total_lines: 850,
      },
      {
        id: "proj-2",
        name: "inventory-zip",
        description: "Inventory manager",
        source_type: "ZIP",
        branch: "main",
        status: "READY",
        total_files: 5,
        total_lines: 240,
      },
    ];

    vi.spyOn(apiModule.api, "get").mockResolvedValue(mockProjects);

    render(
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <DashboardPage />
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("test-fastapi-service")).toBeInTheDocument();
      expect(screen.getByText("inventory-zip")).toBeInTheDocument();
    });

    expect(screen.getByText("A fast API demo")).toBeInTheDocument();
    expect(screen.getAllByText("READY").length).toBeGreaterThan(0);
  });
});
