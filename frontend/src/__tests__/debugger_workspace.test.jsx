import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { ToastProvider } from "../context/ToastContext";
import { DiffViewer } from "../components/debugger/DiffViewer";
import { DebuggerPage } from "../pages/DebuggerPage";
import { api } from "../services/api";

// Mock @monaco-editor/react
vi.mock("@monaco-editor/react", () => {
  return {
    default: ({ value }) => <div data-testid="mock-monaco-editor">{value}</div>,
    DiffEditor: ({ original, modified }) => (
      <div data-testid="mock-diff-editor">
        <span data-testid="diff-orig">{original}</span>
        <span data-testid="diff-mod">{modified}</span>
      </div>
    ),
  };
});

// Mock react-router useParams
vi.mock("react-router-dom", async () => {
  const actual = await vi.importActual("react-router-dom");
  return {
    ...actual,
    useParams: () => ({ projectId: "proj-1234-uuid" }),
  };
});

describe("Phase 6 Debugger Workspace & DiffViewer Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders DiffViewer with file path, line numbers, and pending status controls", () => {
    const handleApprove = vi.fn();
    const handleReject = vi.fn();
    const handleRollback = vi.fn();

    render(
      <DiffViewer
        originalContent="if (role == 'admin') {"
        proposedContent="if ('admin'.equals(role)) {"
        filePath="src/ui/GamePanel.java"
        startLine={145}
        endLine={145}
        patchId="patch_1"
        approvalStatus="PENDING"
        explanation="Replaced reference equality with value equality."
        onApprove={handleApprove}
        onReject={handleReject}
        onRollback={handleRollback}
      />
    );

    expect(screen.getByText("src/ui/GamePanel.java")).toBeInTheDocument();
    expect(screen.getByText("Lines 145-145")).toBeInTheDocument();
    expect(screen.getByText("Pending Review")).toBeInTheDocument();
    expect(screen.getByTestId("diff-orig")).toHaveTextContent("if (role == 'admin') {");
    expect(screen.getByTestId("diff-mod")).toHaveTextContent("if ('admin'.equals(role)) {");

    // Click Approve
    const approveBtn = screen.getByText("Approve & Apply");
    fireEvent.click(approveBtn);
    expect(handleApprove).toHaveBeenCalledWith("patch_1");

    // Click Reject
    const rejectBtn = screen.getByText("Reject");
    fireEvent.click(rejectBtn);
    expect(handleReject).toHaveBeenCalledWith("patch_1");
  });

  it("renders DiffViewer in APPROVED status with Rollback button", () => {
    const handleRollback = vi.fn();

    render(
      <DiffViewer
        originalContent="old code"
        proposedContent="new code"
        filePath="src/ui/GamePanel.java"
        startLine={10}
        endLine={10}
        patchId="patch_2"
        approvalStatus="APPROVED"
        onRollback={handleRollback}
      />
    );

    expect(screen.getByText("Applied & Backed Up")).toBeInTheDocument();
    const rollbackBtn = screen.getByText("Rollback to Backup");
    expect(rollbackBtn).toBeInTheDocument();
    fireEvent.click(rollbackBtn);
    expect(handleRollback).toHaveBeenCalledWith("patch_2");
  });

  it("renders DebuggerPage layout with tabs, header, and issues list", async () => {
    // Mock API responses
    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url.includes("/projects/proj-1234-uuid/debugger/metrics")) {
        return Promise.resolve({
          total_issues: 2,
          critical: 1,
          high: 1,
          medium: 0,
          low: 0,
          issues_fixed: 0,
          pending_fixes: 2,
        });
      }
      if (url.includes("/projects/proj-1234-uuid/debugger/issues")) {
        return Promise.resolve([
          {
            id: "iss_1",
            title: "Potential NullPointerException on playerCar",
            severity: "CRITICAL",
            file_path: "src/ui/GamePanel.java",
            start_line: 145,
            end_line: 145,
            status: "OPEN",
          },
          {
            id: "iss_2",
            title: "String equality using ==",
            severity: "HIGH",
            file_path: "src/game/Login.java",
            start_line: 42,
            end_line: 42,
            status: "OPEN",
          },
        ]);
      }
      if (url.includes("/projects/proj-1234-uuid/files/content")) {
        return Promise.resolve({
          content: "public class GamePanel {\n  playerCar.update();\n}",
        });
      }
      if (url.includes("/projects/proj-1234-uuid")) {
        return Promise.resolve({
          id: "proj-1234-uuid",
          name: "CarRacingGame",
        });
      }
      return Promise.resolve({});
    });

    render(
      <BrowserRouter>
        <ToastProvider>
          <DebuggerPage />
        </ToastProvider>
      </BrowserRouter>
    );

    await waitFor(() => {
      expect(screen.getByText("AI Debugger & Fix Resolution")).toBeInTheDocument();
    });

    expect(screen.getByText("CarRacingGame")).toBeInTheDocument();
    expect(screen.getByText("Run Static Audit")).toBeInTheDocument();
    expect(screen.getByText("1 Critical")).toBeInTheDocument();
    expect(screen.getByText("1 High")).toBeInTheDocument();

    // Verify issue card rendered
    expect(screen.getAllByText("Potential NullPointerException on playerCar").length).toBeGreaterThanOrEqual(1);
    expect(screen.getByText("String equality using ==")).toBeInTheDocument();

    // Switch to Stack Trace tab
    const stackTraceTab = screen.getByText("Stack Trace");
    fireEvent.click(stackTraceTab);
    expect(screen.getByText("Analyze Stack Trace")).toBeInTheDocument();

    // Switch to Test Suites tab
    const testSuitesTab = screen.getByText("Test Suites");
    fireEvent.click(testSuitesTab);
    expect(screen.getByText("Regression Test Discovery")).toBeInTheDocument();
  });
});
