import React, { useState } from "react";
import ReactMarkdown from "react-markdown";
import {
  Sparkles,
  User,
  Copy,
  Check,
  Layers,
  FileCode,
  ShieldCheck,
} from "lucide-react";
import { CitationCard } from "./CitationCard";

export function ChatMessage({ message, onJumpToCitation }) {
  const [copied, setCopied] = useState(false);
  const isUser = message.sender_type === "USER";

  const handleCopy = () => {
    if (!message.content) return;
    navigator.clipboard.writeText(message.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  if (isUser) {
    return (
      <div className="flex justify-end gap-2.5 my-3">
        <div className="max-w-[85%] sm:max-w-[75%] rounded-2xl rounded-tr-sm bg-accent-primary/15 border border-accent-primary/30 p-3.5 text-xs text-content-primary leading-relaxed shadow-sm">
          <p className="whitespace-pre-wrap">{message.content}</p>
        </div>
        <div className="w-7 h-7 rounded-full bg-surface border border-border-subtle flex items-center justify-center text-content-muted shrink-0 mt-0.5">
          <User className="w-3.5 h-3.5" />
        </div>
      </div>
    );
  }

  const citations = message.citations || [];

  // Clean markdown content: strip any trailing "### Sources Cited" or "### Sources" section if present
  const cleanedContent = React.useMemo(() => {
    if (!message.content) return "";
    return message.content
      .replace(/###\s+Sources(?:\s+Cited)?[\s\S]*$/i, "")
      .trim();
  }, [message.content]);

  return (
    <div className="flex gap-3 my-4">
      {/* AI Avatar */}
      <div className="w-7 h-7 rounded-lg bg-accent-primary/15 border border-accent-primary/30 flex items-center justify-center text-accent-secondary shrink-0 mt-0.5 shadow-sm">
        <Sparkles className="w-3.5 h-3.5" />
      </div>

      {/* Assistant Content Container */}
      <div className="flex-1 min-w-0 bg-surface border border-border-subtle rounded-xl p-4 space-y-3.5 shadow-card">
        {/* Top bar: title + actions */}
        <div className="flex items-center justify-between gap-2 border-b border-border-subtle/60 pb-2">
          <div className="flex items-center gap-2">
            <span className="text-xs font-bold text-content-primary">CodeMentor AI</span>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded-full bg-status-success/10 text-status-success border border-status-success/30 flex items-center gap-1">
              <ShieldCheck className="w-3 h-3" />
              <span>Grounded</span>
            </span>
            {message.model && (
              <span className="text-[9px] font-mono px-1.5 py-0.2 rounded bg-canvas border border-border-subtle text-content-muted">
                {message.model === "deterministic-grounded-fallback"
                  ? "Deterministic Fallback"
                  : message.model}
              </span>
            )}
          </div>

          <button
            onClick={handleCopy}
            title="Copy answer"
            className="flex items-center gap-1 px-2 py-1 rounded bg-canvas hover:bg-surface-hover text-[11px] font-mono text-content-muted hover:text-content-primary border border-border-subtle transition-colors"
          >
            {copied ? (
              <>
                <Check className="w-3 h-3 text-status-success" />
                <span className="text-status-success">Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3 h-3" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>

        {/* Markdown answer body */}
        <div className="prose prose-invert prose-xs max-w-none text-xs text-content-primary leading-relaxed space-y-2">
          <ReactMarkdown
            components={{
              h1: ({ node, ...props }) => <h1 className="text-sm font-bold text-content-primary mt-3 mb-1.5" {...props} />,
              h2: ({ node, ...props }) => <h2 className="text-xs font-bold text-content-primary mt-2.5 mb-1" {...props} />,
              h3: ({ node, ...props }) => <h3 className="text-xs font-semibold text-accent-secondary mt-2 mb-1" {...props} />,
              p: ({ node, ...props }) => <div className="leading-relaxed mb-2 text-content-secondary" {...props} />,
              ul: ({ node, ...props }) => <ul className="list-disc pl-4 space-y-1 mb-2 text-content-secondary" {...props} />,
              ol: ({ node, ...props }) => <ol className="list-decimal pl-4 space-y-1 mb-2 text-content-secondary" {...props} />,
              li: ({ node, ...props }) => <li className="leading-relaxed" {...props} />,
              code: ({ node, inline, className, children, ...props }) => {
                if (inline) {
                  return (
                    <code className="px-1 py-0.5 rounded bg-canvas text-accent-secondary font-mono text-[11px] border border-border-subtle" {...props}>
                      {children}
                    </code>
                  );
                }
                return (
                  <pre className="p-3 rounded-lg bg-canvas border border-border-subtle overflow-x-auto my-2 text-[11px] font-mono leading-normal text-content-primary">
                    <code {...props}>{children}</code>
                  </pre>
                );
              },
              blockquote: ({ node, ...props }) => (
                <blockquote className="border-l-2 border-accent-primary/60 pl-3 italic text-content-muted my-2" {...props} />
              ),
            }}
          >
            {cleanedContent}
          </ReactMarkdown>
        </div>

        {/* Verified Citations List */}
        {citations.length > 0 && (
          <div className="pt-3 border-t border-border-subtle/70 space-y-2">
            <div className="flex items-center gap-1.5 text-xs font-mono font-medium text-accent-secondary">
              <Layers className="w-3.5 h-3.5 text-accent-primary" />
              <span>Verified Source Citations ({citations.length})</span>
            </div>
            <div className="grid grid-cols-1 gap-2 pt-1">
              {citations.map((c) => (
                <CitationCard
                  key={c.citation_id || `${c.file_path}-${c.start_line}`}
                  citation={c}
                  onJumpToCitation={onJumpToCitation}
                />
              ))}
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
