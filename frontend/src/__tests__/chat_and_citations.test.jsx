import React from "react";
import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import { CitationCard } from "../components/chat/CitationCard";
import { ChatMessage } from "../components/chat/ChatMessage";
import { ChatPanel } from "../components/chat/ChatPanel";
import { ToastProvider } from "../context/ToastContext";
import { api } from "../services/api";

describe("Phase 4 Grounded Chat & Citation Component Tests", () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it("renders CitationCard with line coordinates, symbol, and triggers jump callback", () => {
    const mockCitation = {
      citation_id: 1,
      file_path: "src/authService.ts",
      start_line: 20,
      end_line: 45,
      symbol_name: "TokenAuthenticator",
      symbol_type: "class",
      language: "typescript",
      code_preview: "export class TokenAuthenticator {\n  verifyToken() {}\n}",
    };

    const handleJump = vi.fn();

    render(
      <CitationCard
        citation={mockCitation}
        onJumpToCitation={handleJump}
      />
    );

    expect(screen.getByText("Source [1]")).toBeInTheDocument();
    expect(screen.getByText("src/authService.ts")).toBeInTheDocument();
    expect(screen.getByText("L20–L45")).toBeInTheDocument();
    expect(screen.getByText("TokenAuthenticator")).toBeInTheDocument();
    expect(screen.getByText(/verifyToken/)).toBeInTheDocument();

    // Click the card
    fireEvent.click(screen.getByText("Source [1]"));
    expect(handleJump).toHaveBeenCalledWith(mockCitation);
  });

  it("renders ChatMessage with Markdown and citation cards", () => {
    const assistantMessage = {
      id: "msg-1",
      sender_type: "ASSISTANT",
      content: "The authentication workflow is handled in [Source 1].",
      citations: [
        {
          citation_id: 1,
          file_path: "server.py",
          start_line: 15,
          end_line: 30,
          symbol_name: "health_check",
          symbol_type: "function",
          code_preview: "def health_check(): pass",
        },
      ],
    };

    const handleJump = vi.fn();

    render(
      <ChatMessage
        message={assistantMessage}
        onJumpToCitation={handleJump}
      />
    );

    expect(screen.getByText("CodeMentor AI")).toBeInTheDocument();
    expect(screen.getByText("Grounded")).toBeInTheDocument();
    expect(screen.getByText(/The authentication workflow is handled in/)).toBeInTheDocument();
    expect(screen.getByText("Verified Source Citations (1)")).toBeInTheDocument();
    expect(screen.getByText("Source [1]")).toBeInTheDocument();
    expect(screen.getByText("server.py")).toBeInTheDocument();
  });

  it("renders ChatPanel, displays starter prompts, and sends message", async () => {
    const mockConv = {
      id: "conv-101",
      project_id: "proj-1",
      title: "Architecture Discussion",
    };

    vi.spyOn(api, "get").mockImplementation((url) => {
      if (url.includes("/conversations/conv-101/messages")) {
        return Promise.resolve([]);
      }
      if (url.includes("/conversations")) {
        return Promise.resolve([mockConv]);
      }
      return Promise.resolve({});
    });

    vi.spyOn(api, "post").mockResolvedValue({
      id: "msg-res",
      conversation_id: "conv-101",
      sender_type: "ASSISTANT",
      content: "This project is built using FastAPI and ChromaDB [Source 1].",
      citations: [
        {
          citation_id: 1,
          file_path: "main.py",
          start_line: 1,
          end_line: 25,
          symbol_name: "app",
          code_preview: "app = FastAPI()",
        },
      ],
    });

    render(
      <ToastProvider>
        <ChatPanel
          projectId="proj-1"
          projectName="E-Commerce API"
          isIndexed={true}
        />
      </ToastProvider>
    );

    // Verify header title
    await waitFor(() => {
      expect(screen.getByText("Architecture Discussion")).toBeInTheDocument();
    });

    // Verify starter prompt appears when empty
    expect(
      screen.getByText("Explain the overall architecture and main entry point.")
    ).toBeInTheDocument();

    // Click starter prompt to send message
    fireEvent.click(
      screen.getByText("Explain the overall architecture and main entry point.")
    );

    // Verify optimistic / returned answer
    await waitFor(() => {
      expect(screen.getByText(/This project is built using FastAPI/)).toBeInTheDocument();
      expect(screen.getByText("Source [1]")).toBeInTheDocument();
    });
  });
});
