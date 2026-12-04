import React from "react";
import { FileCode, ExternalLink, Code2, Layers } from "lucide-react";

export function CitationCard({ citation, onJumpToCitation }) {
  if (!citation) return null;

  return (
    <div
      onClick={() => onJumpToCitation && onJumpToCitation(citation)}
      className="p-2.5 bg-canvas/60 hover:bg-canvas/90 border border-border-subtle hover:border-accent-primary/40 rounded-lg cursor-pointer transition-all group select-none"
    >
      {/* Header row */}
      <div className="flex items-center justify-between gap-2 mb-1.5">
        <div className="flex items-center gap-1.5 min-w-0">
          <span className="text-[10px] font-mono font-bold px-1.5 py-0.2 rounded bg-accent-primary/15 text-accent-secondary border border-accent-primary/30 shrink-0">
            Source [{citation.citation_id}]
          </span>
          <FileCode className="w-3.5 h-3.5 text-content-muted shrink-0" />
          <span className="text-xs font-mono font-medium text-content-primary truncate" title={citation.file_path}>
            {citation.file_path}
          </span>
        </div>

        <div className="flex items-center gap-1.5 shrink-0">
          <span className="text-[10px] font-mono text-accent-secondary/90 bg-surface px-1.5 py-0.5 rounded border border-border-subtle">
            L{citation.start_line}–L{citation.end_line}
          </span>
          <button
            type="button"
            className="p-1 rounded text-content-muted group-hover:text-accent-secondary transition-colors"
            title="Jump to code in editor"
          >
            <ExternalLink className="w-3 h-3" />
          </button>
        </div>
      </div>

      {/* Symbol info if available */}
      {citation.symbol_name && (
        <div className="flex items-center gap-1 mb-1.5 text-[10px] font-mono text-content-muted">
          <Code2 className="w-3 h-3 text-emerald-400" />
          <span>Symbol:</span>
          <span className="text-content-secondary font-medium">{citation.symbol_name}</span>
          {citation.symbol_type && (
            <span className="text-content-muted text-[9px] uppercase">({citation.symbol_type})</span>
          )}
        </div>
      )}

      {/* Code preview snippet (collapsible detail) */}
      {citation.code_preview && (
        <details
          onClick={(e) => e.stopPropagation()}
          className="mt-2 text-[10px] text-content-muted"
        >
          <summary className="cursor-pointer hover:text-accent-secondary select-none font-mono py-0.5 inline-flex items-center gap-1">
            <span>View code snippet</span>
          </summary>
          <div className="mt-1 p-2 rounded bg-surface/80 border border-border-subtle/50 text-[11px] font-mono text-content-secondary leading-relaxed overflow-x-auto whitespace-pre max-h-28">
            {citation.code_preview}
          </div>
        </details>
      )}
    </div>
  );
}
