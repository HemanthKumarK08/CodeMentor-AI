import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { ToastProvider } from "../context/ToastContext";
import { MermaidViewer } from "../components/architecture/MermaidViewer";
import { ArchitecturePage } from "../pages/ArchitecturePage";
import { api } from "../services/api";

// Mock mermaid library
vi.mock("mermaid", () => {
  const mockRender = vi.fn().mockReturnValue(
    Promise.resolve({
      svg: '<svg id="test-svg"><g class="node" id="node_Main"><text>Main</text></g><g class="node" id="node_GameFrame"><text>GameFrame</text></g></svg>',
    })
  );
  return {
    default: {
      initialize: vi.fn(),
      render: mockRender,
    },
    initialize: vi.fn(),
    render: mockRender,
  };
});

// Mock react-router useParams
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useParams: () => ({ projectId: "test-proj-uuid" }),
  };
});

describe("Phase 5 Architecture Visualizer Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders MermaidViewer controls, node count badge and export actions", async () => {
    const mockNodes = [
      { id: "node_Main", label: "Main", type: "class", file_path: "src/main/Main.java" },
      { id: "node_GameFrame", label: "GameFrame", type: "class", file_path: "src/ui/GameFrame.java" },
    ];
    const handleNodeClick = vi.fn();

    render(
      <MermaidViewer
        chart="graph TD; Main-->GameFrame;"
        diagramType="architecture_system"
        title="High-Level System Architecture"
        nodes={mockNodes}
        onNodeClick={handleNodeClick}
      />
    );

    expect(screen.getByText("High-Level System Architecture")).toBeInTheDocument();
    expect(screen.getByText("2 nodes")).toBeInTheDocument();
    expect(screen.getByTitle("Zoom In")).toBeInTheDocument();
    expect(screen.getByTitle("Zoom Out")).toBeInTheDocument();
    expect(screen.getByTitle("Fit to Screen")).toBeInTheDocument();
    expect(screen.getByTitle("Export as SVG")).toBeInTheDocument();
    expect(screen.getByTitle("Copy Mermaid DSL")).toBeInTheDocument();
  });

  it("toggles side panels (Views and Inspector) in ArchitecturePage", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url.includes("/architecture/overview")) {
        return Promise.resolve({
          project_id: "test-proj-uuid",
          metrics: { total_modules: 5, total_classes: 12, total_relationships: 24 },
          tiers: { presentation: ["ui"] },
        });
      }
      if (url.includes("/architecture/diagrams/")) {
        return Promise.resolve({
          diagram_type: "architecture_system",
          title: "System Architecture",
          supported: true,
          mermaid_source: "graph TD; UI-->Engine;",
          nodes: [{ id: "ui", label: "UI", type: "package" }],
          edges: [],
        });
      }
      if (url.includes("/projects/")) {
        return Promise.resolve({ id: "test-proj-uuid", name: "Car Racing Game", total_files: 22 });
      }
      return Promise.resolve({});
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <ArchitecturePage />
        </ToastProvider>
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("Car Racing Game")).toBeInTheDocument();
    });

    const viewsBtn = screen.getByTitle("Toggle Views panel");
    const inspectorBtn = screen.getByTitle("Toggle Inspector panel");
    expect(viewsBtn).toBeInTheDocument();
    expect(inspectorBtn).toBeInTheDocument();

    // Toggle off Views panel
    expect(screen.getByText("Architecture Views")).toBeInTheDocument();
    fireEvent.click(viewsBtn);
    expect(screen.queryByText("Architecture Views")).not.toBeInTheDocument();

    // Toggle off Inspector panel
    expect(screen.getByText("Component Inspector")).toBeInTheDocument();
    fireEvent.click(inspectorBtn);
    expect(screen.queryByText("Component Inspector")).not.toBeInTheDocument();
  });

  it("renders ArchitecturePage with metrics header, view selector and inspector", async () => {
    // Mock API responses
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url.includes("/architecture/overview")) {
        return Promise.resolve({
          project_id: "test-proj-uuid",
          metrics: {
            total_modules: 5,
            total_classes: 12,
            total_relationships: 24,
            circular_dependencies_count: 0,
          },
          tiers: {
            presentation: ["ui"],
            controller: ["engine"],
            domain: ["model"],
          },
        });
      }
      if (url.includes("/architecture/diagrams/")) {
        return Promise.resolve({
          diagram_type: "architecture_system",
          title: "System Architecture",
          supported: true,
          mermaid_source: "graph TD; UI-->Engine;",
          nodes: [
            { id: "ui", label: "UI", type: "package" },
            { id: "engine", label: "Engine", type: "package" },
          ],
          edges: [],
        });
      }
      if (url.includes("/projects/")) {
        return Promise.resolve({
          id: "test-proj-uuid",
          name: "Car Racing Game",
          source_type: "ZIP",
          total_files: 22,
          is_indexed: true,
        });
      }
      return Promise.resolve({});
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <ArchitecturePage />
        </ToastProvider>
      </BrowserRouter>
    );

    // Verify initial load and header elements
    await waitFor(() => {
      expect(screen.getByText("Car Racing Game")).toBeInTheDocument();
    });

    expect(screen.getByText("Architecture Visualizer")).toBeInTheDocument();
    expect(screen.getAllByText("System Architecture").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("Module Dependencies")).toBeInTheDocument();
    expect(screen.getByText("Class Diagram")).toBeInTheDocument();
    expect(screen.getByText("Call Graph")).toBeInTheDocument();
    expect(screen.getByText("Execution Flow")).toBeInTheDocument();
    expect(screen.getByText("Data Flow")).toBeInTheDocument();
    expect(screen.getByText("Component Inspector")).toBeInTheDocument();
    expect(screen.getByText("AI Insights")).toBeInTheDocument();
  });
});
