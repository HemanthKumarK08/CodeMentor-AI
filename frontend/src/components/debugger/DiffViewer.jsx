import React, { useState } from "react";
import { DiffEditor } from "@monaco-editor/react";
import { CheckCircle2, XCircle, RotateCcw, Columns, AlignJustify, ShieldAlert, Sparkles, Loader2 } from "lucide-react";

export function DiffViewer({
  originalContent = "",
  proposedContent = "",
  language = "java",
  filePath = "",
  startLine = 1,
  endLine = 1,
  patchId = "",
  approvalStatus = "PENDING",
  explanation = "",
  sideEffects = "",
  suggestedTests = [],
  onApprove,
  onReject,
  onRollback,
  isApplying = false,
  isRollingBack = false,
}) {
  const [sideBySide, setSideBySide] = useState(true);

  // Map file extension to Monaco language
  const getMonacoLang = (path, fallback) => {
    if (!path) return fallback || "plaintext";
    const ext = path.split(".").pop().toLowerCase();
    switch (ext) {
      case "java": return "java";
      case "py": return "python";
      case "js":
      case "jsx": return "javascript";
      case "ts":
      case "tsx": return "typescript";
      case "sql": return "sql";
      case "json": return "json";
      default: return fallback || "plaintext";
    }
  };

  const monacoLang = getMonacoLang(filePath, language);

  return (
    <div className="flex flex-col h-full bg-[#18181b] border border-border-subtle rounded-lg overflow-hidden shadow-xl">
      {/* Diff Header */}
      <div className="flex items-center justify-between px-4 py-2.5 bg-[#121214] border-b border-border-subtle">
        <div className="flex items-center gap-3">
          <div className="flex items-center gap-1.5 px-2 py-0.5 rounded bg-surface-raised border border-border-subtle font-mono text-xs text-content-main">
            <span className="font-semibold text-accent">{filePath || "Source File"}</span>
            <span className="text-content-muted">Lines {startLine}-{endLine}</span>
          </div>

          {/* Status Badge */}
          {approvalStatus === "APPROVED" && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
              <CheckCircle2 className="w-3 h-3" />
              Applied & Backed Up
            </span>
          )}
          {approvalStatus === "ROLLED_BACK" && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
              <RotateCcw className="w-3 h-3" />
              Rolled Back
            </span>
          )}
          {approvalStatus === "PENDING" && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-indigo-500/10 text-indigo-400 border border-indigo-500/20">
              <Sparkles className="w-3 h-3" />
              Pending Review
            </span>
          )}
          {approvalStatus === "REJECTED" && (
            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-xs font-medium bg-red-500/10 text-red-400 border border-red-500/20">
              <XCircle className="w-3 h-3" />
              Rejected
            </span>
          )}
        </div>

        {/* View Controls & Action Buttons */}
        <div className="flex items-center gap-2">
          {/* Side by side vs Inline toggle */}
          <div className="flex items-center bg-surface-sunken p-0.5 rounded border border-border-subtle">
            <button
              onClick={() => setSideBySide(true)}
              title="Side-by-side View"
              className={`p-1.5 rounded text-xs transition-colors ${
                sideBySide ? "bg-surface-raised text-content-main shadow" : "text-content-muted hover:text-content-main"
              }`}
            >
              <Columns className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={() => setSideBySide(false)}
              title="Inline View"
              className={`p-1.5 rounded text-xs transition-colors ${
                !sideBySide ? "bg-surface-raised text-content-main shadow" : "text-content-muted hover:text-content-main"
              }`}
            >
              <AlignJustify className="w-3.5 h-3.5" />
            </button>
          </div>

          {/* Action Buttons */}
          {approvalStatus === "PENDING" && (
            <>
              <button
                onClick={() => onReject && onReject(patchId)}
                className="px-2.5 py-1 text-xs font-medium text-red-400 hover:text-red-300 hover:bg-red-500/10 border border-red-500/20 rounded transition-colors"
              >
                Reject
              </button>
              <button
                onClick={() => onApprove && onApprove(patchId)}
                disabled={isApplying}
                className="flex items-center gap-1.5 px-3 py-1 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 rounded transition-colors shadow-sm"
              >
                {isApplying ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <CheckCircle2 className="w-3.5 h-3.5" />}
                Approve & Apply
              </button>
            </>
          )}

          {approvalStatus === "APPROVED" && (
            <button
              onClick={() => onRollback && onRollback(patchId)}
              disabled={isRollingBack}
              className="flex items-center gap-1.5 px-3 py-1 text-xs font-medium text-amber-300 hover:text-amber-200 bg-amber-500/10 hover:bg-amber-500/20 border border-amber-500/30 rounded transition-colors"
            >
              {isRollingBack ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RotateCcw className="w-3.5 h-3.5" />}
              Rollback to Backup
            </button>
          )}
        </div>
      </div>

      {/* Editor Surface */}
      <div className="flex-1 min-h-[360px] relative">
        <DiffEditor
          height="100%"
          language={monacoLang}
          original={originalContent}
          modified={proposedContent}
          theme="vs-dark"
          options={{
            readOnly: true,
            renderSideBySide: sideBySide,
            minimap: { enabled: false },
            fontSize: 13,
            lineNumbers: "on",
            scrollBeyondLastLine: false,
            automaticLayout: true,
            wordWrap: "on",
            originalEditable: false,
            glyphMargin: false,
            renderOverviewRuler: true,
          }}
        />
      </div>

      {/* Patch Metadata / Safety Footer */}
      {(explanation || sideEffects || (suggestedTests && suggestedTests.length > 0)) && (
        <div className="p-3 bg-[#121214] border-t border-border-subtle text-xs space-y-2">
          {explanation && (
            <div className="text-content-subtle">
              <strong className="text-content-main font-semibold">Fix rationale:</strong> {explanation}
            </div>
          )}
          {sideEffects && (
            <div className="flex items-start gap-1.5 text-amber-400/90">
              <ShieldAlert className="w-3.5 h-3.5 shrink-0 mt-0.5" />
              <span><strong>Side effects:</strong> {sideEffects}</span>
            </div>
          )}
          {suggestedTests && suggestedTests.length > 0 && (
            <div className="text-content-muted flex items-center gap-2 flex-wrap">
              <strong className="text-content-main">Recommended verification:</strong>
              {suggestedTests.map((t, idx) => (
                <span key={idx} className="font-mono bg-surface-sunken px-1.5 py-0.5 rounded text-[11px] border border-border-subtle">
                  {t}
                </span>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
