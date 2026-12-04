import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { CodeViewer, ImageViewer } from "../components/editor/CodeViewer";
import * as apiModule from "../services/api";

describe("Workstream B: Secure Image Preview & CodeViewer Media Handling", () => {
  const mockCreateObjectURL = vi.fn();
  const mockRevokeObjectURL = vi.fn();

  beforeEach(() => {
    vi.restoreAllMocks();
    globalThis.URL.createObjectURL = mockCreateObjectURL.mockReturnValue("blob:http://localhost:5173/mock-uuid-1234");
    globalThis.URL.revokeObjectURL = mockRevokeObjectURL;
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("renders ImageViewer with authenticated blob fetch and zoom controls for PNG image", async () => {
    const mockBlob = new Blob(["fake-png-binary-data"], { type: "image/png" });
    const getBlobSpy = vi.spyOn(apiModule.api, "getBlob").mockResolvedValue(mockBlob);

    const fileData = {
      file_path: "src/assets/player.png",
      file_name: "player.png",
      language: "Binary",
      size_bytes: 127818,
      total_lines: 0,
      content: "[Binary file]",
      is_binary: true,
    };

    render(
      <CodeViewer
        projectId="test-proj-uuid"
        fileData={fileData}
      />
    );

    // Initial state: shows loading indicator
    expect(screen.getByText("src/assets/player.png")).toBeInTheDocument();
    expect(screen.getByText("PNG")).toBeInTheDocument();

    await waitFor(() => {
      expect(getBlobSpy).toHaveBeenCalledWith("/projects/test-proj-uuid/files/raw?path=src%2Fassets%2Fplayer.png");
      expect(mockCreateObjectURL).toHaveBeenCalledWith(mockBlob);
    });

    // Image element rendered with object URL
    const img = screen.getByAltText("player.png");
    expect(img).toBeInTheDocument();
    expect(img.src).toBe("blob:http://localhost:5173/mock-uuid-1234");

    // Check zoom controls
    expect(screen.getByText("100%")).toBeInTheDocument();
    const zoomInBtn = screen.getByTitle("Zoom In");
    const zoomOutBtn = screen.getByTitle("Zoom Out");
    const resetBtn = screen.getByTitle("Reset Zoom (1:1)");

    // Zoom In
    fireEvent.click(zoomInBtn);
    expect(screen.getByText("125%")).toBeInTheDocument();

    // Zoom In again
    fireEvent.click(zoomInBtn);
    expect(screen.getByText("150%")).toBeInTheDocument();

    // Zoom Out
    fireEvent.click(zoomOutBtn);
    expect(screen.getByText("125%")).toBeInTheDocument();

    // Reset Zoom
    fireEvent.click(resetBtn);
    expect(screen.getByText("100%")).toBeInTheDocument();
  });

  it("revokes object URL upon component unmount", async () => {
    const mockBlob = new Blob(["fake-jpg-binary-data"], { type: "image/jpeg" });
    vi.spyOn(apiModule.api, "getBlob").mockResolvedValue(mockBlob);

    const fileData = {
      file_path: "src/assets/road.jpg",
      file_name: "road.jpg",
      language: "Binary",
      size_bytes: 397736,
      total_lines: 0,
      content: "[Binary file]",
      is_binary: true,
    };

    const { unmount } = render(
      <CodeViewer
        projectId="test-proj-uuid"
        fileData={fileData}
      />
    );

    await waitFor(() => {
      expect(mockCreateObjectURL).toHaveBeenCalled();
    });

    unmount();

    expect(mockRevokeObjectURL).toHaveBeenCalledWith("blob:http://localhost:5173/mock-uuid-1234");
  });

  it("renders explicit SVG Security Policy notice and rejects inline rendering of SVG files", () => {
    const fileData = {
      file_path: "src/assets/logo.svg",
      file_name: "logo.svg",
      language: "xml",
      size_bytes: 4096,
      total_lines: 45,
      content: "<svg><script>alert(1)</script></svg>",
      is_binary: false,
    };

    render(
      <CodeViewer
        projectId="test-proj-uuid"
        fileData={fileData}
      />
    );

    expect(screen.getByText("SVG Inline Preview Disabled")).toBeInTheDocument();
    expect(screen.getByText(/Scalable Vector Graphics can contain executable JavaScript scripts/i)).toBeInTheDocument();
    expect(screen.getByText(/Supported raster formats: PNG, JPEG, GIF, WebP/i)).toBeInTheDocument();
    expect(screen.getByText("SVG")).toBeInTheDocument();
  });

  it("renders Binary File Preview Unavailable for non-image binary files", () => {
    const fileData = {
      file_path: "bin/GamePanel.class",
      file_name: "GamePanel.class",
      language: "Binary",
      size_bytes: 8192,
      total_lines: 0,
      content: "[Binary file]",
      is_binary: true,
    };

    render(
      <CodeViewer
        projectId="test-proj-uuid"
        fileData={fileData}
      />
    );

    expect(screen.getByText("Binary File Preview Unavailable")).toBeInTheDocument();
    expect(screen.getByText(/This file contains binary data/i)).toBeInTheDocument();
    expect(screen.getByText("Binary")).toBeInTheDocument();
  });

  it("handles image fetch failures gracefully with error message", async () => {
    vi.spyOn(apiModule.api, "getBlob").mockRejectedValue(new Error("File not found or access denied"));

    const fileData = {
      file_path: "src/assets/corrupted.png",
      file_name: "corrupted.png",
      language: "Binary",
      size_bytes: 512,
      total_lines: 0,
      content: "[Binary file]",
      is_binary: true,
    };

    render(
      <CodeViewer
        projectId="test-proj-uuid"
        fileData={fileData}
      />
    );

    await waitFor(() => {
      expect(screen.getByText("Failed to display image")).toBeInTheDocument();
      expect(screen.getByText("File not found or access denied")).toBeInTheDocument();
    });
  });
});
