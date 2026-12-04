import React, { useState, useEffect, useRef } from "react";
import {
  Send,
  Plus,
  Sparkles,
  Trash2,
  Edit2,
  Check,
  X,
  MessageSquare,
  AlertCircle,
  HelpCircle,
  RefreshCw,
  Cpu,
} from "lucide-react";
import { ChatMessage } from "./ChatMessage";
import { LoadingSpinner } from "../ui/LoadingSpinner";
import { useToast } from "../../context/ToastContext";
import { api } from "../../services/api";

const STARTER_PROMPTS = [
  "Explain the overall architecture and main entry point.",
  "How does authentication and token validation work?",
  "Where is the database connection established?",
  "Which API handles user registration?",
];

export function ChatPanel({
  projectId,
  projectName = "Repository",
  isIndexed = false,
  onJumpToCitation,
  className = "",
}) {
  const toast = useToast();
  const [conversations, setConversations] = useState([]);
  const [activeConv, setActiveConv] = useState(null);
  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");

  const [loadingConvs, setLoadingConvs] = useState(true);
  const [loadingMsgs, setLoadingMsgs] = useState(false);
  const [sending, setSending] = useState(false);
  const [errorBanner, setErrorBanner] = useState(null);

  const [isEditingTitle, setIsEditingTitle] = useState(false);
  const [editedTitle, setEditedTitle] = useState("");

  const messagesEndRef = useRef(null);
  const textareaRef = useRef(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView?.({ behavior: "smooth" });
  };

  // 1. Fetch conversations for project
  useEffect(() => {
    let isMounted = true;

    async function loadConversations() {
      if (!projectId) return;
      setLoadingConvs(true);
      try {
        const convList = await api.get(`/projects/${projectId}/conversations`);
        if (!isMounted) return;
        setConversations(convList);

        if (convList.length > 0) {
          setActiveConv(convList[0]);
        } else {
          // Auto create initial conversation
          const newConv = await api.post(`/projects/${projectId}/conversations`, {
            title: "New Conversation",
          });
          if (isMounted) {
            setConversations([newConv]);
            setActiveConv(newConv);
          }
        }
      } catch (err) {
        if (isMounted) {
          console.error("Failed to load conversations:", err);
        }
      } finally {
        if (isMounted) setLoadingConvs(false);
      }
    }

    loadConversations();

    return () => {
      isMounted = false;
    };
  }, [projectId]);

  // 2. Fetch messages for active conversation
  useEffect(() => {
    let isMounted = true;

    async function loadMessages() {
      if (!activeConv?.id) {
        setMessages([]);
        return;
      }
      setLoadingMsgs(true);
      setErrorBanner(null);
      try {
        const history = await api.get(`/conversations/${activeConv.id}/messages`);
        if (isMounted) {
          setMessages(history);
          setTimeout(scrollToBottom, 100);
        }
      } catch (err) {
        if (isMounted) {
          setErrorBanner("Failed to retrieve conversation history.");
        }
      } finally {
        if (isMounted) setLoadingMsgs(false);
      }
    }

    loadMessages();

    return () => {
      isMounted = false;
    };
  }, [activeConv?.id]);

  // Handle New Conversation
  const handleNewConversation = async () => {
    try {
      const newConv = await api.post(`/projects/${projectId}/conversations`, {
        title: "New Conversation",
      });
      setConversations((prev) => [newConv, ...prev]);
      setActiveConv(newConv);
      setMessages([]);
      setInput("");
      setErrorBanner(null);
    } catch (err) {
      toast.error(err.message || "Failed to create conversation");
    }
  };

  // Handle Rename Conversation
  const handleSaveTitle = async () => {
    if (!editedTitle.trim() || !activeConv) return;
    try {
      const updated = await api.patch(`/conversations/${activeConv.id}`, {
        title: editedTitle.trim(),
      });
      setActiveConv(updated);
      setConversations((prev) =>
        prev.map((c) => (c.id === updated.id ? { ...c, title: updated.title } : c))
      );
      setIsEditingTitle(false);
    } catch (err) {
      toast.error(err.message || "Failed to rename conversation");
    }
  };

  // Handle Delete Conversation
  const handleDeleteConversation = async (e, convId) => {
    e.stopPropagation();
    try {
      await api.delete(`/conversations/${convId}`);
      toast.success("Conversation deleted");
      const remaining = conversations.filter((c) => c.id !== convId);
      setConversations(remaining);
      if (activeConv?.id === convId) {
        if (remaining.length > 0) {
          setActiveConv(remaining[0]);
        } else {
          handleNewConversation();
        }
      }
    } catch (err) {
      toast.error(err.message || "Failed to delete conversation");
    }
  };

  // Handle Send Question
  const handleSendMessage = async (textToSend = null) => {
    const text = (textToSend || input).trim();
    if (!text || sending || !activeConv) return;

    setInput("");
    setErrorBanner(null);

    // Optimistically append user message to UI
    const tempUserMsg = {
      id: `temp-${Date.now()}`,
      conversation_id: activeConv.id,
      sender_type: "USER",
      content: text,
      created_at: new Date().toISOString(),
      citations: [],
    };
    setMessages((prev) => [...prev, tempUserMsg]);
    setSending(true);
    setTimeout(scrollToBottom, 50);

    try {
      const assistantMsg = await api.post(`/conversations/${activeConv.id}/messages`, {
        content: text,
      });

      // Update message thread
      setMessages((prev) => [...prev, assistantMsg]);

      // If active conversation title was updated, sync it
      if (activeConv.title === "New Conversation") {
        const words = text.split(" ");
        const newTitle = words.slice(0, 6).join(" ") + (words.length > 6 ? "..." : "");
        setActiveConv((prev) => ({ ...prev, title: newTitle }));
        setConversations((prev) =>
          prev.map((c) => (c.id === activeConv.id ? { ...c, title: newTitle } : c))
        );
      }

      setTimeout(scrollToBottom, 100);
    } catch (err) {
      setErrorBanner(
        err.message || "Failed to generate answer. Check Gemini API key configuration."
      );
    } finally {
      setSending(false);
    }
  };

  // Enter to send, Shift+Enter for newline
  const handleKeyDown = (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      handleSendMessage();
    }
  };

  return (
    <div className={`flex flex-col h-full min-h-0 bg-surface border border-border-subtle rounded-xl overflow-hidden shadow-card ${className}`}>
      {/* Top Bar: Conversation selector & actions */}
      <div className="h-12 px-3.5 bg-sidebar/70 border-b border-border-subtle flex items-center justify-between gap-2 select-none">
        <div className="flex items-center gap-2 min-w-0">
          <MessageSquare className="w-4 h-4 text-accent-secondary shrink-0" />

          {isEditingTitle ? (
            <div className="flex items-center gap-1 min-w-0">
              <input
                type="text"
                value={editedTitle}
                onChange={(e) => setEditedTitle(e.target.value)}
                className="px-2 py-0.5 text-xs bg-canvas border border-accent-primary/50 rounded text-content-primary focus:outline-none"
                autoFocus
              />
              <button
                onClick={handleSaveTitle}
                className="p-1 text-status-success hover:bg-surface-hover rounded"
              >
                <Check className="w-3.5 h-3.5" />
              </button>
              <button
                onClick={() => setIsEditingTitle(false)}
                className="p-1 text-content-muted hover:bg-surface-hover rounded"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          ) : (
            <div className="flex items-center gap-1.5 min-w-0">
              <span className="text-xs font-bold text-content-primary truncate max-w-[200px]">
                {activeConv?.title || "Codebase Chat"}
              </span>
              <button
                onClick={() => {
                  setEditedTitle(activeConv?.title || "");
                  setIsEditingTitle(true);
                }}
                className="p-1 text-content-muted hover:text-content-primary rounded hover:bg-surface-hover transition-colors"
                title="Rename conversation"
              >
                <Edit2 className="w-3 h-3" />
              </button>
            </div>
          )}
        </div>

        {/* Right action controls */}
        <div className="flex items-center gap-2">
          {conversations.length > 1 && (
            <select
              value={activeConv?.id || ""}
              onChange={(e) => {
                const found = conversations.find((c) => c.id === e.target.value);
                if (found) setActiveConv(found);
              }}
              className="text-[11px] font-mono px-2 py-1 bg-canvas border border-border-subtle rounded-md text-content-secondary max-w-[130px] truncate focus:outline-none"
            >
              {conversations.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.title}
                </option>
              ))}
            </select>
          )}

          <button
            onClick={handleNewConversation}
            className="flex items-center gap-1 px-2.5 py-1 rounded-md bg-canvas hover:bg-surface-hover border border-border-subtle text-xs font-medium text-content-secondary hover:text-content-primary transition-colors"
            title="Start new conversation"
          >
            <Plus className="w-3.5 h-3.5" />
            <span className="hidden sm:inline">New Chat</span>
          </button>
        </div>
      </div>

      {/* Message Thread Scroll Area */}
      <div className="flex-1 min-h-0 overflow-y-auto p-4 space-y-4">
        {loadingMsgs ? (
          <div className="h-full flex flex-col items-center justify-center gap-2">
            <LoadingSpinner size="md" />
            <span className="text-xs font-mono text-content-muted">Loading messages...</span>
          </div>
        ) : messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center p-6 text-center">
            <div className="w-12 h-12 rounded-xl bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-secondary mb-3 shadow-card">
              <Sparkles className="w-6 h-6" />
            </div>
            <h3 className="text-sm font-bold text-content-primary mb-1">
              Ask about {projectName}
            </h3>
            <p className="text-xs text-content-secondary max-w-sm mb-6 leading-relaxed">
              Ask questions about architecture, endpoints, database schema, or authentication.
              Every answer is grounded in actual source files with clickable citations.
            </p>

            {/* Starter Prompt Pills */}
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 w-full max-w-lg">
              {STARTER_PROMPTS.map((prompt, idx) => (
                <button
                  key={idx}
                  onClick={() => handleSendMessage(prompt)}
                  className="p-2.5 text-left text-xs bg-canvas/70 hover:bg-canvas border border-border-subtle hover:border-accent-primary/40 rounded-lg text-content-secondary hover:text-content-primary transition-all group"
                >
                  <span className="group-hover:text-accent-secondary transition-colors">
                    {prompt}
                  </span>
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => (
            <ChatMessage
              key={msg.id}
              message={msg}
              onJumpToCitation={onJumpToCitation}
            />
          ))
        )}

        {/* Live typing / thinking state */}
        {sending && (
          <div className="flex gap-3 my-4 animate-in fade-in duration-200">
            <div className="w-7 h-7 rounded-lg bg-accent-primary/15 border border-accent-primary/30 flex items-center justify-center text-accent-secondary shrink-0 mt-0.5">
              <Sparkles className="w-3.5 h-3.5 animate-spin" />
            </div>
            <div className="bg-surface border border-border-subtle rounded-xl p-3.5 flex items-center gap-2.5 text-xs text-content-muted font-mono">
              <div className="flex gap-1">
                <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-bounce" />
                <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-bounce [animation-delay:0.2s]" />
                <span className="w-1.5 h-1.5 rounded-full bg-accent-primary animate-bounce [animation-delay:0.4s]" />
              </div>
              <span>Searching codebase & reasoning with Gemini...</span>
            </div>
          </div>
        )}

        <div ref={messagesEndRef} />
      </div>

      {/* Error Banner */}
      {errorBanner && (
        <div className="px-4 py-2.5 bg-status-error/10 border-t border-status-error/30 flex items-center justify-between text-xs text-status-error">
          <div className="flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{errorBanner}</span>
          </div>
          <button
            onClick={() => handleSendMessage()}
            className="text-xs underline hover:text-white font-medium ml-2"
          >
            Retry
          </button>
        </div>
      )}

      {/* Message Composer Area */}
      <div className="shrink-0 p-3 bg-sidebar/50 border-t border-border-subtle">
        <div className="relative flex items-center">
          <textarea
            ref={textareaRef}
            rows={1}
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder={
              isIndexed
                ? "Ask anything about this codebase... (Enter to send, Shift+Enter for new line)"
                : "Repository is indexing. You can ask questions once indexing is ready..."
            }
            disabled={sending}
            className="w-full resize-none pl-3 pr-12 py-2.5 text-xs bg-canvas border border-border-subtle rounded-xl text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary/50 transition-colors"
          />

          <button
            onClick={() => handleSendMessage()}
            disabled={!input.trim() || sending}
            className={`absolute right-2 p-1.5 rounded-lg transition-all ${
              input.trim() && !sending
                ? "bg-accent-primary hover:bg-accent-secondary text-white shadow-sm"
                : "text-content-muted/40 cursor-not-allowed"
            }`}
            title="Send question"
          >
            <Send className="w-4 h-4" />
          </button>
        </div>
      </div>
    </div>
  );
}
