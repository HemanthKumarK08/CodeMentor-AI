import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { ToastProvider } from "../context/ToastContext";
import { TestGenerationPage } from "../pages/TestGenerationPage";
import { api } from "../services/api";

// Mock @monaco-editor/react
vi.mock("@monaco-editor/react", () => {
  return {
    default: ({ value }) => <div data-testid="mock-monaco-editor">{value}</div>,
  };
});

// Mock react-router useParams
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useParams: () => ({ projectId: "proj-tg-1234" }),
  };
});

describe("Phase 7 Test Generation Workspace Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders TestGenerationPage with detected framework banner and target configuration", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-tg-1234") {
        return Promise.resolve({
          id: "proj-tg-1234",
          name: "Car Racing Game",
          language: "java",
        });
      }
      if (url === "/projects/proj-tg-1234/test-generation/framework") {
        return Promise.resolve({
          detected_framework: "junit5",
          language: "java",
          build_tool: "maven",
          manifest_path: "pom.xml",
          recommended_command: "mvn test",
          installed_test_libraries: ["JUnit 5 (Jupiter)", "Mockito"],
        });
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites") {
        return Promise.resolve([]);
      }
      return Promise.reject(new Error("Not found"));
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <TestGenerationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    // Wait for project title and framework banner
    await waitFor(() => {
      expect(screen.getByText("Intelligent Test Generator")).toBeInTheDocument();
      expect(screen.getByText("/ Car Racing Game")).toBeInTheDocument();
      expect(screen.getAllByText(/junit5/i)[0]).toBeInTheDocument();
      expect(screen.getByText("Safe-Disabled Mode")).toBeInTheDocument();
    });

    // Check target types and categories
    expect(screen.getByText("Unit Tests")).toBeInTheDocument();
    expect(screen.getByText("Edge Cases")).toBeInTheDocument();
    expect(screen.getByText("Defensive Security")).toBeInTheDocument();

    // Check action button
    expect(screen.getByRole("button", { name: /generate test suite/i })).toBeInTheDocument();
  });

  it("displays structured test cases with priority, input, and assertion strategy", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-tg-1234") {
        return Promise.resolve({ id: "proj-tg-1234", name: "Car Racing Game" });
      }
      if (url === "/projects/proj-tg-1234/test-generation/framework") {
        return Promise.resolve({ detected_framework: "junit5", build_tool: "maven", recommended_command: "mvn test" });
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites") {
        return Promise.resolve([
          {
            id: "suite-1",
            title: "GamePanel Test Suite (junit5)",
            framework: "junit5",
            target_type: "FILE",
            target_identifier: "src/game/GamePanel.java",
            quality_score: 88,
            test_case_count: 2,
            created_at: new Date().toISOString(),
          },
        ]);
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites/suite-1") {
        return Promise.resolve({
          id: "suite-1",
          project_id: "proj-tg-1234",
          title: "GamePanel Test Suite (junit5)",
          framework: "junit5",
          target_type: "FILE",
          target_identifier: "src/game/GamePanel.java",
          quality_score: 88,
          test_cases: [
            {
              id: "tc-1",
              test_id: "TC-01",
              title: "test_gamepanel_successful_initialization",
              category: "UNIT",
              priority: "HIGH",
              preconditions: "Valid game config",
              input_data: "Standard parameters",
              expected_output: "GamePanel instance initialized",
              assertion_strategy: "assertNotNull and default score 0",
            },
            {
              id: "tc-2",
              test_id: "TC-02",
              title: "test_gamepanel_null_handling",
              category: "EDGE_CASE",
              priority: "HIGH",
              preconditions: "None",
              input_data: "null parameter",
              expected_output: "Gracefully handles null or throws IllegalArgumentException",
              assertion_strategy: "assertThrows or fallback",
            },
          ],
          created_at: new Date().toISOString(),
        });
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites/suite-1/quality") {
        return Promise.resolve({
          suite_id: "suite-1",
          quality_score: 88,
          assertion_density: 2.5,
          edge_case_ratio: 0.5,
          negative_test_ratio: 0.25,
          missing_scenarios: [],
          warnings: [],
          improvement_advice: "Comprehensive unit and edge case coverage.",
        });
      }
      return Promise.reject(new Error("Not found"));
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <TestGenerationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    // Wait for test cases
    await waitFor(() => {
      expect(screen.getByText("TC-01")).toBeInTheDocument();
      expect(screen.getByText("test_gamepanel_successful_initialization")).toBeInTheDocument();
      expect(screen.getByText("TC-02")).toBeInTheDocument();
      expect(screen.getByText("test_gamepanel_null_handling")).toBeInTheDocument();
      expect(screen.getByText("88")).toBeInTheDocument();
      expect(screen.getByText("Grade A")).toBeInTheDocument();
    });

    // Check assertion strategy
    expect(screen.getByText(/assertNotNull and default score 0/i)).toBeInTheDocument();
  });

  it("navigates to Run (Safe-Disabled) tab and displays recommended local command", async () => {
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url === "/projects/proj-tg-1234") {
        return Promise.resolve({ id: "proj-tg-1234", name: "Car Racing Game", local_path: "/storage/vaults/racing" });
      }
      if (url === "/projects/proj-tg-1234/test-generation/framework") {
        return Promise.resolve({ detected_framework: "junit5", build_tool: "maven", recommended_command: "mvn test" });
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites") {
        return Promise.resolve([
          {
            id: "suite-1",
            title: "GamePanel Test Suite (junit5)",
            framework: "junit5",
            target_type: "FILE",
            target_identifier: "src/game/GamePanel.java",
            quality_score: 90,
            test_case_count: 1,
            created_at: new Date().toISOString(),
          },
        ]);
      }
      if (url === "/projects/proj-tg-1234/test-generation/suites/suite-1") {
        return Promise.resolve({
          id: "suite-1",
          project_id: "proj-tg-1234",
          title: "GamePanel Test Suite (junit5)",
          framework: "junit5",
          target_type: "FILE",
          target_identifier: "src/game/GamePanel.java",
          quality_score: 90,
          test_cases: [],
          created_at: new Date().toISOString(),
        });
      }
      return Promise.resolve(null);
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <TestGenerationPage />
        </ToastProvider>
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText("GamePanel Test Suite (junit5)")[0]).toBeInTheDocument();
    });

    // Click Run (Safe-Disabled) tab
    const runTab = screen.getByRole("button", { name: /run \(safe-disabled\)/i });
    fireEvent.click(runTab);

    // Verify Safe-Disabled explanation and command banner
    expect(screen.getByText("Safe-Disabled Test Execution Mode")).toBeInTheDocument();
    expect(screen.getByText(/not executed directly on your host machine/i)).toBeInTheDocument();
    expect(screen.getByText("$ mvn test")).toBeInTheDocument();
  });
});
