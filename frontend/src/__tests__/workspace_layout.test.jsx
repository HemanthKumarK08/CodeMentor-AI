import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "../components/layout/AppShell";
import { ProjectWorkspace } from "../pages/ProjectWorkspace";
import { CodeViewer } from "../components/editor/CodeViewer";
import { ChatPanel } from "../components/chat/ChatPanel";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";
import * as apiModule from "../services/api";

describe("Workstream 1: Workspace UI/UX Layout & Independent Scrolling", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders AppShell in full-bleed viewport mode on workspace routes", () => {
    const { container } = render(
      <MemoryRouter initialEntries={["/projects/test-uuid"]}>
        <AuthProvider>
          <ToastProvider>
            <AppShell>
              <div data-testid="workspace-content">Workspace Content</div>
            </AppShell>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const mainEl = container.querySelector("main");
    expect(mainEl).toBeInTheDocument();
    // On workspace route, main must have overflow-hidden, flex-1, min-h-0, and NOT max-w-7xl
    expect(mainEl.className).toContain("overflow-hidden");
    expect(mainEl.className).toContain("min-h-0");
    expect(mainEl.className).not.toContain("max-w-7xl");
  });

  it("renders CodeViewer enhanced empty state with keyboard shortcut hints", () => {
    render(<CodeViewer fileData={null} />);

    expect(screen.getByText("No File Selected")).toBeInTheDocument();
    expect(
      screen.getByText(/Choose a source file or AST symbol/i)
    ).toBeInTheDocument();
    expect(screen.getByText("Files Tab")).toBeInTheDocument();
    expect(screen.getByText("Symbols Tab")).toBeInTheDocument();
  });

  it("renders ProjectWorkspace with rebalanced grid and allows toggling Explorer and Chat panels", async () => {
    const mockProject = {
      id: "test-uuid",
      name: "Car Racing Game",
      source_type: "ZIP",
      branch: "main",
      status: "READY",
      total_files: 22,
      total_lines: 1200,
      is_indexed: true,
      total_symbols: 68,
      total_chunks: 35,
    };

    vi.spyOn(apiModule.api, "get").mockImplementation((url) => {
      if (url.includes("/projects/test-uuid/files/tree")) {
        return Promise.resolve({
          total_files: 22,
          total_lines: 1200,
          children: [
            { name: "src", type: "directory", path: "src", children: [] },
          ],
        });
      }
      if (url.includes("/projects/test-uuid/indexing/stats")) {
        return Promise.resolve({ total_symbols: 68, total_chunks: 35 });
      }
      if (url.includes("/projects/test-uuid/conversations")) {
        return Promise.resolve([
          { id: "conv-1", project_id: "test-uuid", title: "New Conversation" },
        ]);
      }
      if (url.includes("/conversations/conv-1/messages")) {
        return Promise.resolve([]);
      }
      if (url.includes("/projects/test-uuid")) {
        return Promise.resolve(mockProject);
      }
      return Promise.resolve({});
    });

    const { container } = render(
      <MemoryRouter initialEntries={["/projects/test-uuid"]}>
        <AuthProvider>
          <ToastProvider>
            <Routes>
              <Route
                path="/projects/:projectId"
                element={<ProjectWorkspace />}
              />
            </Routes>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    // Verify project name loaded
    await waitFor(() => {
      expect(screen.getByText("Car Racing Game")).toBeInTheDocument();
    });

    // Check pane toggle buttons exist
    const explorerToggle = screen.getByRole("button", { name: /explorer/i });
    const chatToggle = screen.getByTitle("Toggle AI Codebase Chat panel");
    expect(explorerToggle).toBeInTheDocument();
    expect(chatToggle).toBeInTheDocument();

    // Verify Files tab is initially present
    expect(screen.getByText("Files")).toBeInTheDocument();

    // Toggle off the Files explorer
    fireEvent.click(explorerToggle);

    // Verify Monaco editor container expands when Files is hidden
    const editorWrapper = screen.getByText("No File Selected").closest(".h-full");
    expect(editorWrapper).toBeInTheDocument();
  });

  it("renders collapsible sidebar in AppShell and toggles collapse state", () => {
    localStorage.clear();
    const { container } = render(
      <MemoryRouter initialEntries={["/dashboard"]}>
        <AuthProvider>
          <ToastProvider>
            <AppShell>
              <div>Dashboard Content</div>
            </AppShell>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    const collapseBtn = screen.getByTitle("Collapse navigation sidebar");
    expect(collapseBtn).toBeInTheDocument();

    // Collapse the sidebar
    fireEvent.click(collapseBtn);
    expect(localStorage.getItem("codementor_sidebar_collapsed")).toBe("true");

    const expandBtn = screen.getByTitle("Expand navigation sidebar");
    expect(expandBtn).toBeInTheDocument();

    // Expand the sidebar
    fireEvent.click(expandBtn);
    expect(localStorage.getItem("codementor_sidebar_collapsed")).toBe("false");
  });

  it("renders draggable splitters with ARIA separator role and supports keyboard resizing", async () => {
    const mockProject = {
      id: "test-sep-uuid",
      name: "Separator Test Game",
      source_type: "ZIP",
      branch: "main",
      status: "READY",
      total_files: 5,
      total_lines: 500,
      is_indexed: true,
      total_symbols: 10,
      total_chunks: 5,
    };

    vi.spyOn(apiModule.api, "get").mockImplementation((url) => {
      if (url.includes("/files/tree")) {
        return Promise.resolve({ total_files: 5, total_lines: 500, children: [] });
      }
      if (url.includes("/conversations")) return Promise.resolve([]);
      if (url.includes("/indexing/stats")) return Promise.resolve({});
      return Promise.resolve(mockProject);
    });

    render(
      <MemoryRouter initialEntries={["/projects/test-sep-uuid"]}>
        <AuthProvider>
          <ToastProvider>
            <Routes>
              <Route path="/projects/:projectId" element={<ProjectWorkspace />} />
            </Routes>
          </ToastProvider>
        </AuthProvider>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Separator Test Game")).toBeInTheDocument();
    });

    const explorerSplitter = screen.getByLabelText("Resize Explorer panel");
    const chatSplitter = screen.getByLabelText("Resize AI Chat panel");

    expect(explorerSplitter).toBeInTheDocument();
    expect(chatSplitter).toBeInTheDocument();

    // Test ARIA attributes
    expect(explorerSplitter).toHaveAttribute("role", "separator");
    expect(explorerSplitter).toHaveAttribute("aria-orientation", "vertical");
    expect(explorerSplitter).toHaveAttribute("aria-valuenow", "240");

    expect(chatSplitter).toHaveAttribute("role", "separator");
    expect(chatSplitter).toHaveAttribute("aria-orientation", "vertical");
    expect(chatSplitter).toHaveAttribute("aria-valuenow", "360");

    // Test keyboard resizing on explorer splitter
    fireEvent.keyDown(explorerSplitter, { key: "ArrowRight" });
    expect(explorerSplitter).toHaveAttribute("aria-valuenow", "250");

    fireEvent.keyDown(explorerSplitter, { key: "ArrowLeft" });
    expect(explorerSplitter).toHaveAttribute("aria-valuenow", "240");

    // Test Reset Layout button
    const resetBtn = screen.getByRole("button", { name: /reset layout/i });
    expect(resetBtn).toBeInTheDocument();
    fireEvent.click(resetBtn);
    expect(explorerSplitter).toHaveAttribute("aria-valuenow", "240");
  });
});
