import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { SymbolExplorer } from "../components/symbols/SymbolExplorer";
import { CodeViewer } from "../components/editor/CodeViewer";
import { api } from "../services/api";

// Mock Monaco Editor for test environment
vi.mock("@monaco-editor/react", () => ({
  default: ({ value, language, onMount }) => {
    return (
      <div data-testid="mock-monaco-editor" data-language={language}>
        <pre>{value}</pre>
      </div>
    );
  },
}));

describe("Phase 3 Symbol Explorer & CodeViewer Line Navigation Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders not-indexed empty state when repository is not indexed", () => {
    const handleTriggerIndex = vi.fn();
    render(
      <SymbolExplorer
        projectId="proj-123"
        isIndexed={false}
        onTriggerIndex={handleTriggerIndex}
      />
    );

    expect(screen.getByText("AST Symbols Not Indexed")).toBeInTheDocument();
    expect(
      screen.getByText(/Index this repository to extract functions, classes, interfaces/i)
    ).toBeInTheDocument();

    const indexBtn = screen.getByRole("button", { name: /Index Repository/i });
    expect(indexBtn).toBeInTheDocument();
    fireEvent.click(indexBtn);
    expect(handleTriggerIndex).toHaveBeenCalledTimes(1);
  });

  it("fetches and renders extracted symbols with filters and badges", async () => {
    const mockSymbols = [
      {
        id: "sym-1",
        project_id: "proj-123",
        repository_file_id: 1,
        file_path: "app/core/security.py",
        symbol_name: "create_access_token",
        symbol_type: "function",
        language: "python",
        parent_symbol: null,
        start_line: 42,
        end_line: 60,
      },
      {
        id: "sym-2",
        project_id: "proj-123",
        repository_file_id: 2,
        file_path: "app/models/user.py",
        symbol_name: "User",
        symbol_type: "class",
        language: "python",
        parent_symbol: null,
        start_line: 12,
        end_line: 35,
      },
      {
        id: "sym-3",
        project_id: "proj-123",
        repository_file_id: 3,
        file_path: "schema.sql",
        symbol_name: "CREATE TABLE users",
        symbol_type: "table",
        language: "sql",
        parent_symbol: null,
        start_line: 1,
        end_line: 15,
      },
    ];

    vi.spyOn(api, "get").mockResolvedValueOnce({
      total: 3,
      page: 1,
      limit: 100,
      pages: 1,
      symbols: mockSymbols,
    });

    const handleSelectSymbol = vi.fn();

    render(
      <SymbolExplorer
        projectId="proj-123"
        isIndexed={true}
        onSelectSymbol={handleSelectSymbol}
      />
    );

    // Verify search and headers
    expect(screen.getByPlaceholderText(/Search functions, classes/i)).toBeInTheDocument();

    // Wait for symbols to populate
    await waitFor(() => {
      expect(screen.getByText("create_access_token")).toBeInTheDocument();
      expect(screen.getByText("User")).toBeInTheDocument();
      expect(screen.getByText("CREATE TABLE users")).toBeInTheDocument();
    });

    // Check line ranges
    expect(screen.getByText("L42-L60")).toBeInTheDocument();
    expect(screen.getByText("L12-L35")).toBeInTheDocument();

    // Click on a symbol to trigger callback
    fireEvent.click(screen.getByText("create_access_token"));
    expect(handleSelectSymbol).toHaveBeenCalledWith(mockSymbols[0]);
  });

  it("renders targetRange banner and clear button in CodeViewer", () => {
    const fileData = {
      file_path: "app/core/security.py",
      language: "python",
      total_lines: 100,
      size_bytes: 2048,
      content: "def create_access_token():\n    pass\n",
    };

    const targetRange = {
      start_line: 42,
      end_line: 60,
      symbol_name: "create_access_token",
      symbol_type: "function",
    };

    const handleClear = vi.fn();

    render(
      <CodeViewer
        fileData={fileData}
        targetRange={targetRange}
        onClearTargetRange={handleClear}
      />
    );

    expect(screen.getByText(/Inspecting symbol:/i)).toBeInTheDocument();
    expect(screen.getByText("create_access_token")).toBeInTheDocument();
    expect(screen.getByText(/Lines L42-L60/i)).toBeInTheDocument();

    // Test clear highlight button
    const clearBtn = screen.getByTitle("Clear Highlight");
    expect(clearBtn).toBeInTheDocument();
    fireEvent.click(clearBtn);
    expect(handleClear).toHaveBeenCalledTimes(1);
  });
});
