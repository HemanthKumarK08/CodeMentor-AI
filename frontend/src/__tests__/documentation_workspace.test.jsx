import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { ToastProvider } from "../context/ToastContext";
import { DocumentationPage } from "../pages/DocumentationPage";
import { api } from "../services/api";

// Mock @monaco-editor/react
vi.mock("@monaco-editor/react", () => {
  return {
    default: ({ value }) => <div data-testid="mock-monaco-editor">{value}</div>,
  };
});

// Mock MermaidViewer
vi.mock("../components/architecture/MermaidViewer", () => {
  return {
    MermaidViewer: ({ chart }) => <div data-testid="mock-mermaid-viewer">{chart}</div>,
  };
});

// Mock react-router useParams
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useParams: () => ({ projectId: "proj-doc-1234" }),
  };
});

describe("Phase 7 Documentation Workspace Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders DocumentationPage layout with document type options and header", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-doc-1234") {
        return Promise.resolve({
          id: "proj-doc-1234",
          name: "Car Racing Game",
          language: "java",
        });
      }
      if (url === "/projects/proj-doc-1234/documentation") {
        return Promise.resolve([]);
      }
      return Promise.reject(new Error("Not found"));
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <DocumentationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    // Wait for project title
    await waitFor(() => {
      expect(screen.getByText("Documentation Generator")).toBeInTheDocument();
      expect(screen.getByText("/ Car Racing Game")).toBeInTheDocument();
    });

    // Check all 6 document types are present
    expect(screen.getByText("README.md")).toBeInTheDocument();
    expect(screen.getByText("API Reference")).toBeInTheDocument();
    expect(screen.getByText("Architecture Spec")).toBeInTheDocument();
    expect(screen.getByText("Code Documentation")).toBeInTheDocument();
    expect(screen.getByText("Database & Schema")).toBeInTheDocument();
    expect(screen.getByText("Technical Design (TDD)")).toBeInTheDocument();

    // Check Generate Documentation button
    expect(screen.getByRole("button", { name: /generate documentation/i })).toBeInTheDocument();
  });

  it("renders document preview with citations and grounding confidence score", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-doc-1234") {
        return Promise.resolve({
          id: "proj-doc-1234",
          name: "Car Racing Game",
          language: "java",
        });
      }
      if (url === "/projects/proj-doc-1234/documentation") {
        return Promise.resolve([
          {
            id: "doc-1",
            project_id: "proj-doc-1234",
            doc_type: "README",
            title: "Car Racing Game - README (v1)",
            version: 1,
            created_at: new Date().toISOString(),
          },
        ]);
      }
      if (url === "/projects/proj-doc-1234/documentation/doc-1") {
        return Promise.resolve({
          id: "doc-1",
          project_id: "proj-doc-1234",
          doc_type: "README",
          title: "Car Racing Game - README (v1)",
          version: 1,
          content_markdown: "# Car Racing Game\n\nVerified Java 2D Arcade Racing Simulator.",
          confidence_score: 0.96,
          citations: [
            {
              file_path: "src/game/GamePanel.java",
              start_line: 1,
              end_line: 45,
              symbol_name: "GamePanel",
            },
          ],
          warnings: [],
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
      }
      return Promise.reject(new Error("Not found"));
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <DocumentationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    // Wait for document detail
    await waitFor(() => {
      expect(screen.getAllByText("Car Racing Game - README (v1)")[0]).toBeInTheDocument();
      expect(screen.getByText("96%")).toBeInTheDocument();
      expect(screen.getByText("Verified Grounded")).toBeInTheDocument();
    });

    // Check citation
    expect(screen.getByText("src/game/GamePanel.java")).toBeInTheDocument();
    expect(screen.getByText("L1-L45")).toBeInTheDocument();
  });

  it("toggles between Preview, Raw Markdown, and Split view modes", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-doc-1234") {
        return Promise.resolve({ id: "proj-doc-1234", name: "Car Racing Game" });
      }
      if (url === "/projects/proj-doc-1234/documentation") {
        return Promise.resolve([
          { id: "doc-1", doc_type: "README", title: "Car Racing Game - README (v1)", version: 1, created_at: new Date().toISOString() },
        ]);
      }
      if (url === "/projects/proj-doc-1234/documentation/doc-1") {
        return Promise.resolve({
          id: "doc-1",
          doc_type: "README",
          title: "Car Racing Game - README (v1)",
          version: 1,
          content_markdown: "## Architecture Summary",
          confidence_score: 0.95,
          citations: [],
          warnings: [],
          created_at: new Date().toISOString(),
          updated_at: new Date().toISOString(),
        });
      }
      return Promise.reject(new Error("Not found"));
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <DocumentationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText("Car Racing Game - README (v1)")[0]).toBeInTheDocument();
    });

    // Click Raw Markdown
    const rawBtn = screen.getByRole("button", { name: /raw markdown/i });
    fireEvent.click(rawBtn);
    expect(screen.getByTestId("mock-monaco-editor")).toBeInTheDocument();

    // Click Split View
    const splitBtn = screen.getByRole("button", { name: /split view/i });
    fireEvent.click(splitBtn);
    expect(screen.getByTestId("mock-monaco-editor")).toBeInTheDocument();

    // Click Preview
    const previewBtn = screen.getByRole("button", { name: /preview/i });
    fireEvent.click(previewBtn);
    expect(screen.getByText("Architecture Summary")).toBeInTheDocument();
  });
});
