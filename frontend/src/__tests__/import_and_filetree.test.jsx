import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { BrowserRouter } from "react-router-dom";
import { ImportRepoPage } from "../pages/ImportRepoPage";
import { FileTree } from "../components/file-tree/FileTree";
import { AuthProvider } from "../context/AuthContext";
import { ToastProvider } from "../context/ToastContext";

describe("Phase 2 Repository Import & File Tree Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ImportRepoPage with ZIP and GitHub tabs and toggles between them", () => {
    render(
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <ImportRepoPage />
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    );

    // Initial ZIP tab content
    expect(screen.getByText("Upload ZIP Archive")).toBeInTheDocument();
    expect(screen.getByText(/drag and drop your project zip archive/i)).toBeInTheDocument();

    // Click GitHub Import tab
    const githubTab = screen.getByRole("button", { name: /public github repository/i });
    fireEvent.click(githubTab);

    // Should now show GitHub URL input and branch
    expect(screen.getByText("Public GitHub Repository")).toBeInTheDocument();
    expect(screen.getByPlaceholderText(/https:\/\/github.com\/octocat\/Hello-World/i)).toBeInTheDocument();
  });

  it("validates GitHub URL in frontend before submission", async () => {
    render(
      <BrowserRouter>
        <AuthProvider>
          <ToastProvider>
            <ImportRepoPage />
          </ToastProvider>
        </AuthProvider>
      </BrowserRouter>
    );

    // Switch to GitHub tab
    const githubTab = screen.getByRole("button", { name: /public github repository/i });
    fireEvent.click(githubTab);

    const input = screen.getByPlaceholderText(/https:\/\/github.com\/octocat\/Hello-World/i);
    fireEvent.change(input, { target: { value: "https://evil.com/repo" } });

    const submitBtn = screen.getByRole("button", { name: /clone and ingest from github/i });
    expect(submitBtn).not.toBeDisabled();
    fireEvent.click(submitBtn);

    // Toast with error message about invalid format
    await waitFor(() => {
      expect(screen.getByText(/invalid github url/i)).toBeInTheDocument();
    });
  });

  it("renders hierarchical FileTree and triggers file selection", () => {
    const mockTree = [
      {
        name: "src",
        path: "src",
        type: "directory",
        children: [
          {
            name: "main.py",
            path: "src/main.py",
            type: "file",
            language: "Python",
            size: 1024,
            lines: 45,
          },
          {
            name: "schema.sql",
            path: "src/schema.sql",
            type: "file",
            language: "SQL",
            size: 512,
            lines: 20,
          },
        ],
      },
      {
        name: "README.md",
        path: "README.md",
        type: "file",
        language: "Markdown",
        size: 300,
        lines: 15,
      },
    ];

    const onSelectFile = vi.fn();

    render(
      <FileTree
        tree={mockTree}
        selectedPath="src/main.py"
        onSelectFile={onSelectFile}
      />
    );

    expect(screen.getByText("src")).toBeInTheDocument();
    expect(screen.getByText("main.py")).toBeInTheDocument();
    expect(screen.getByText("schema.sql")).toBeInTheDocument();
    expect(screen.getByText("README.md")).toBeInTheDocument();

    // Click on schema.sql
    const sqlFile = screen.getByText("schema.sql");
    fireEvent.click(sqlFile);

    expect(onSelectFile).toHaveBeenCalledWith(
      expect.objectContaining({ path: "src/schema.sql", language: "SQL" })
    );
  });
});
