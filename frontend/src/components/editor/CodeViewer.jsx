import React, { useState, useRef, useEffect } from "react";
import Editor from "@monaco-editor/react";
import {
  Copy,
  Check,
  FileCode,
  Code2,
  Sparkles,
  X,
  Binary,
  Image as ImageIcon,
  ZoomIn,
  ZoomOut,
  RotateCcw,
  AlertTriangle,
} from "lucide-react";
import { LoadingSpinner } from "../ui/LoadingSpinner";
import { api } from "../../services/api";

function mapLanguageToMonaco(language = "") {
  const lang = (language || "").toLowerCase();
  if (lang === "python") return "python";
  if (lang === "javascript") return "javascript";
  if (lang === "typescript" || lang === "tsx") return "typescript";
  if (lang === "java") return "java";
  if (lang === "sql") return "sql";
  if (lang === "json") return "json";
  if (lang === "markdown") return "markdown";
  if (lang === "html") return "html";
  if (lang === "css") return "css";
  if (lang === "shell") return "shell";
  if (lang === "yaml") return "yaml";
  if (lang === "xml") return "xml";
  if (lang === "go") return "go";
  if (lang === "rust") return "rust";
  if (lang === "c" || lang === "c++") return "cpp";
  return "plaintext";
}

function getFileExtension(filePath = "") {
  if (!filePath) return "";
  const idx = filePath.lastIndexOf(".");
  return idx !== -1 ? filePath.slice(idx).toLowerCase() : "";
}

export function ImageViewer({ fileData, projectId, className = "" }) {
  const [blobUrl, setBlobUrl] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [dimensions, setDimensions] = useState(null);

  const effectiveProjectId = projectId || fileData?.project_id;
  const filePath = fileData?.file_path;

  useEffect(() => {
    let isCancelled = false;
    let createdUrl = null;

    async function fetchImage() {
      if (!filePath) return;
      if (!effectiveProjectId) {
        setError("Missing project identifier for secure image retrieval.");
        setIsLoading(false);
        return;
      }

      setIsLoading(true);
      setError(null);
      setDimensions(null);
      setZoom(1);

      try {
        const blob = await api.getBlob(
          `/projects/${effectiveProjectId}/files/raw?path=${encodeURIComponent(filePath)}`
        );
        if (isCancelled) return;
        if (typeof URL !== "undefined" && typeof URL.createObjectURL === "function") {
          createdUrl = URL.createObjectURL(blob);
          setBlobUrl(createdUrl);
        }
      } catch (err) {
        if (isCancelled) return;
        setError(err.message || "Failed to load authenticated image asset.");
      } finally {
        if (!isCancelled) {
          setIsLoading(false);
        }
      }
    }

    fetchImage();

    return () => {
      isCancelled = true;
      if (createdUrl && typeof URL !== "undefined" && typeof URL.revokeObjectURL === "function") {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [filePath, effectiveProjectId]);

  const handleZoomIn = () => {
    setZoom((prev) => Math.min(4, Number((prev + 0.25).toFixed(2))));
  };

  const handleZoomOut = () => {
    setZoom((prev) => Math.max(0.25, Number((prev - 0.25).toFixed(2))));
  };

  const handleZoomReset = () => {
    setZoom(1);
  };

  const formatSize = (bytes) => {
    if (!bytes && bytes !== 0) return "";
    if (bytes >= 1024 * 1024) {
      return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
    }
    return `${(bytes / 1024).toFixed(1)} KB`;
  };

  const ext = getFileExtension(fileData.file_name || filePath).replace(".", "").toUpperCase() || "IMAGE";

  return (
    <div
      className={`flex flex-col h-full min-h-0 bg-canvas border border-border-subtle rounded-xl overflow-hidden shadow-card ${className}`}
    >
      {/* Header bar with controls */}
      <div className="h-10 px-4 bg-sidebar/80 border-b border-border-subtle flex items-center justify-between select-none shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <ImageIcon className="w-4 h-4 text-accent-secondary shrink-0" />
          <span className="text-xs font-mono text-content-primary truncate font-medium">
            {fileData.file_path}
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-accent-secondary font-semibold">
            {ext}
          </span>
          {dimensions && (
            <span className="hidden sm:inline text-[11px] font-mono text-content-muted">
              ({dimensions.width} × {dimensions.height} px)
            </span>
          )}
        </div>

        <div className="flex items-center gap-3">
          <span className="text-[11px] font-mono text-content-muted hidden sm:inline">
            {formatSize(fileData.size_bytes)}
          </span>

          <div className="flex items-center gap-1 bg-surface border border-border-subtle rounded-lg p-0.5">
            <button
              onClick={handleZoomOut}
              disabled={zoom <= 0.25 || isLoading || !!error}
              title="Zoom Out"
              aria-label="Zoom Out"
              className="p-1 rounded hover:bg-surface-hover text-content-secondary hover:text-content-primary disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
            >
              <ZoomOut className="w-3.5 h-3.5" />
            </button>
            <span className="text-[11px] font-mono text-content-secondary px-1.5 min-w-[42px] text-center select-none font-medium">
              {Math.round(zoom * 100)}%
            </span>
            <button
              onClick={handleZoomIn}
              disabled={zoom >= 4 || isLoading || !!error}
              title="Zoom In"
              aria-label="Zoom In"
              className="p-1 rounded hover:bg-surface-hover text-content-secondary hover:text-content-primary disabled:opacity-40 disabled:hover:bg-transparent transition-colors"
            >
              <ZoomIn className="w-3.5 h-3.5" />
            </button>
            <button
              onClick={handleZoomReset}
              disabled={zoom === 1 || isLoading || !!error}
              title="Reset Zoom (1:1)"
              aria-label="Reset Zoom"
              className="p-1 rounded hover:bg-surface-hover text-content-secondary hover:text-content-primary disabled:opacity-40 disabled:hover:bg-transparent transition-colors ml-0.5 border-l border-border-subtle pl-1.5"
            >
              <RotateCcw className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Main Image Stage */}
      <div className="flex-1 w-full min-h-0 overflow-auto flex items-center justify-center p-6 bg-canvas/60 relative">
        {isLoading && (
          <div className="flex flex-col items-center justify-center text-center">
            <LoadingSpinner size="lg" />
            <span className="text-xs font-mono text-content-muted mt-3">Loading image preview...</span>
          </div>
        )}

        {error && (
          <div className="flex flex-col items-center justify-center text-center p-6 max-w-md">
            <div className="w-10 h-10 rounded-full bg-status-error/10 text-status-error flex items-center justify-center mb-3">
              <AlertTriangle className="w-5 h-5" />
            </div>
            <p className="text-sm font-medium text-content-primary mb-1">Failed to display image</p>
            <p className="text-xs text-status-error mb-2">{error}</p>
            <p className="text-[11px] text-content-muted">Verify file permissions or project access.</p>
          </div>
        )}

        {!isLoading && !error && blobUrl && (
          <div className="relative inline-flex items-center justify-center border border-border-subtle/70 rounded-lg p-3 bg-surface/30 shadow-card backdrop-blur-sm max-w-full max-h-full">
            <img
              src={blobUrl}
              alt={fileData.file_name}
              onLoad={(e) => {
                setDimensions({
                  width: e.target.naturalWidth,
                  height: e.target.naturalHeight,
                });
              }}
              style={{
                transform: `scale(${zoom})`,
                transformOrigin: "center center",
                transition: "transform 0.15s ease-out",
              }}
              className="max-w-full max-h-[68vh] object-contain rounded select-none shadow-sm"
            />
          </div>
        )}
      </div>
    </div>
  );
}

export function CodeViewer({
  fileData,
  projectId = null,
  isLoading = false,
  error = null,
  targetRange = null,
  onClearTargetRange = null,
  className = "",
}) {
  const [copied, setCopied] = useState(false);
  const editorRef = useRef(null);
  const monacoRef = useRef(null);
  const containerRef = useRef(null);
  const decorationsRef = useRef([]);

  useEffect(() => {
    if (!containerRef.current || typeof ResizeObserver === "undefined") return;
    const ro = new ResizeObserver(() => {
      if (editorRef.current) {
        editorRef.current.layout();
      }
    });
    ro.observe(containerRef.current);
    return () => ro.disconnect();
  }, []);

  const handleCopy = () => {
    if (!fileData?.content) return;
    navigator.clipboard.writeText(fileData.content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const handleEditorDidMount = (editor, monaco) => {
    editorRef.current = editor;
    monacoRef.current = monaco;
    applyTargetHighlight();
  };

  const applyTargetHighlight = () => {
    if (!editorRef.current || !monacoRef.current) return;
    const editor = editorRef.current;
    const monaco = monacoRef.current;

    if (targetRange && targetRange.start_line) {
      const startLine = targetRange.start_line;
      const endLine = targetRange.end_line || startLine;

      editor.revealLineInCenter(startLine);
      editor.setSelection(new monaco.Range(startLine, 1, endLine, 1000));

      const newDecorations = [
        {
          range: new monaco.Range(startLine, 1, endLine, 1),
          options: {
            isWholeLine: true,
            className: "bg-accent-primary/20",
          },
        },
      ];
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, newDecorations);
    } else {
      decorationsRef.current = editor.deltaDecorations(decorationsRef.current, []);
    }
  };

  useEffect(() => {
    applyTargetHighlight();
  }, [targetRange, fileData]);

  if (isLoading) {
    return (
      <div className={`flex flex-col items-center justify-center h-full bg-canvas/40 ${className}`}>
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted mt-3">Loading file content...</span>
      </div>
    );
  }

  if (error) {
    return (
      <div className={`flex flex-col items-center justify-center h-full bg-canvas/40 p-6 text-center ${className}`}>
        <div className="w-10 h-10 rounded-full bg-status-error/10 text-status-error flex items-center justify-center mb-3">
          <FileCode className="w-5 h-5" />
        </div>
        <p className="text-sm font-medium text-content-primary mb-1">Failed to read file</p>
        <p className="text-xs text-status-error max-w-md">{error}</p>
      </div>
    );
  }

  if (!fileData) {
    return (
      <div
        className={`flex flex-col items-center justify-center h-full min-h-0 bg-surface/50 border border-border-subtle rounded-xl text-center p-8 select-none shadow-card ${className}`}
      >
        <div className="w-14 h-14 rounded-2xl bg-accent-primary/10 border border-accent-primary/25 flex items-center justify-center text-accent-secondary mb-4 shadow-sm animate-in fade-in duration-200">
          <Code2 className="w-7 h-7" />
        </div>
        <h3 className="text-sm font-semibold text-content-primary mb-1">
          No File Selected
        </h3>
        <p className="text-xs text-content-muted max-w-sm leading-relaxed mb-6">
          Choose a source file or AST symbol from the explorer on the left to inspect its implementation, line structure, and syntax.
        </p>
        <div className="flex flex-col sm:flex-row items-center gap-2.5 text-[11px] font-mono text-content-muted/80 bg-canvas/60 px-4 py-2.5 rounded-lg border border-border-subtle/70">
          <span className="flex items-center gap-1.5">
            <kbd className="px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-content-secondary font-semibold text-[10px]">
              Files Tab
            </kbd>
            <span>Browse directory tree</span>
          </span>
          <span className="hidden sm:inline text-border-subtle">•</span>
          <span className="flex items-center gap-1.5">
            <kbd className="px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-accent-secondary font-semibold text-[10px]">
              Symbols Tab
            </kbd>
            <span>Jump to function or class</span>
          </span>
        </div>
      </div>
    );
  }

  const ext = getFileExtension(fileData.file_name || fileData.file_path);
  const isRaster = [".png", ".jpg", ".jpeg", ".gif", ".webp"].includes(ext);
  const isSvg = ext === ".svg";

  // Handle SVG security policy notification
  if (isSvg) {
    return (
      <div className={`flex flex-col h-full min-h-0 bg-canvas border border-border-subtle rounded-xl overflow-hidden shadow-card ${className}`}>
        <div className="h-10 px-4 bg-sidebar/80 border-b border-border-subtle flex items-center justify-between select-none">
          <div className="flex items-center gap-2 min-w-0">
            <AlertTriangle className="w-4 h-4 text-amber-400 shrink-0" />
            <span className="text-xs font-mono text-content-primary truncate font-medium">
              {fileData.file_path}
            </span>
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-400 font-semibold">
              SVG
            </span>
          </div>
          <div className="text-[11px] font-mono text-content-muted">
            {(fileData.size_bytes / 1024).toFixed(1)} KB
          </div>
        </div>
        <div className="flex-1 flex flex-col items-center justify-center p-8 text-center bg-canvas/30">
          <div className="w-12 h-12 rounded-xl bg-amber-500/10 border border-amber-500/30 flex items-center justify-center text-amber-400 mb-3 shadow-card">
            <AlertTriangle className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-medium text-content-primary mb-1">SVG Inline Preview Disabled</h3>
          <p className="text-xs text-content-muted max-w-md leading-relaxed mb-4">
            SVG inline preview is disabled for security policy enforcement. Scalable Vector Graphics can contain executable JavaScript scripts or XML external entity references.
          </p>
          <div className="px-3 py-1.5 rounded-lg bg-surface border border-border-subtle text-xs font-mono text-content-secondary">
            Supported raster formats: PNG, JPEG, GIF, WebP
          </div>
        </div>
      </div>
    );
  }

  // Handle Supported Raster Image Formats
  if (isRaster) {
    return (
      <ImageViewer
        fileData={fileData}
        projectId={projectId}
        className={className}
      />
    );
  }

  // Handle Binary Files Cleanly (Never render binary junk in Monaco)
  if (fileData.is_binary) {
    return (
      <div className={`flex flex-col h-full min-h-0 bg-canvas border border-border-subtle rounded-xl overflow-hidden shadow-card ${className}`}>
        <div className="h-10 px-4 bg-sidebar/80 border-b border-border-subtle flex items-center justify-between select-none">
          <div className="flex items-center gap-2 min-w-0">
            <FileCode className="w-4 h-4 text-amber-400 shrink-0" />
            <span className="text-xs font-mono text-content-primary truncate font-medium">
              {fileData.file_path}
            </span>
            <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-amber-500/10 border border-amber-500/30 text-amber-400">
              Binary
            </span>
          </div>
          <div className="text-[11px] font-mono text-content-muted">
            {(fileData.size_bytes / 1024).toFixed(1)} KB
          </div>
        </div>
        <div className="flex-1 flex flex-col items-center justify-center p-8 text-center bg-canvas/30">
          <div className="w-12 h-12 rounded-xl bg-surface border border-border-subtle flex items-center justify-center text-amber-400 mb-3 shadow-card">
            <Binary className="w-6 h-6" />
          </div>
          <h3 className="text-sm font-medium text-content-primary mb-1">Binary File Preview Unavailable</h3>
          <p className="text-xs text-content-muted max-w-sm leading-relaxed mb-4">
            This file contains binary data (e.g. compiled bytecode, audio, or archive data) and cannot be displayed as source code in the editor.
          </p>
          <div className="px-3 py-1.5 rounded-lg bg-surface border border-border-subtle text-xs font-mono text-content-secondary">
            {fileData.file_name} • {(fileData.size_bytes / 1024).toFixed(1)} KB
          </div>
        </div>
      </div>
    );
  }

  const monacoLanguage = mapLanguageToMonaco(fileData.language);

  return (
    <div className={`flex flex-col h-full min-h-0 bg-canvas border border-border-subtle rounded-xl overflow-hidden shadow-card ${className}`}>
      {/* Code Header Bar */}
      <div className="h-10 px-4 bg-sidebar/80 border-b border-border-subtle flex items-center justify-between select-none">
        <div className="flex items-center gap-2 min-w-0">
          <FileCode className="w-4 h-4 text-accent-secondary shrink-0" />
          <span className="text-xs font-mono text-content-primary truncate font-medium">
            {fileData.file_path}
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-accent-secondary">
            {fileData.language}
          </span>
        </div>

        <div className="flex items-center gap-3">
          <div className="flex items-center gap-2 text-[11px] font-mono text-content-muted">
            <span>{fileData.total_lines} lines</span>
            <span>•</span>
            <span>{(fileData.size_bytes / 1024).toFixed(1)} KB</span>
          </div>

          <button
            onClick={handleCopy}
            title="Copy code"
            className="flex items-center gap-1 px-2 py-1 rounded bg-surface hover:bg-surface-hover text-xs text-content-secondary hover:text-content-primary border border-border-subtle transition-colors"
          >
            {copied ? (
              <>
                <Check className="w-3.5 h-3.5 text-status-success" />
                <span className="text-status-success">Copied</span>
              </>
            ) : (
              <>
                <Copy className="w-3.5 h-3.5" />
                <span>Copy</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Target Symbol Highlight Banner */}
      {targetRange && targetRange.symbol_name && (
        <div className="px-4 py-1.5 bg-accent-primary/10 border-b border-accent-primary/20 flex items-center justify-between text-xs font-mono text-accent-secondary animate-in fade-in duration-150">
          <div className="flex items-center gap-2 truncate">
            <Sparkles className="w-3.5 h-3.5 text-accent-primary shrink-0" />
            <span>
              Inspecting symbol: <strong className="text-content-primary">{targetRange.symbol_name}</strong>
              {targetRange.symbol_type && (
                <span className="text-content-muted text-[11px] ml-1">({targetRange.symbol_type})</span>
              )}
            </span>
            <span className="text-content-muted text-[11px]">
              • Lines L{targetRange.start_line}-L{targetRange.end_line || targetRange.start_line}
            </span>
          </div>

          {onClearTargetRange && (
            <button
              onClick={onClearTargetRange}
              className="p-1 rounded hover:bg-accent-primary/20 text-content-muted hover:text-content-primary transition-colors"
              title="Clear Highlight"
            >
              <X className="w-3 h-3" />
            </button>
          )}
        </div>
      )}

      {/* Monaco Code Editor */}
      <div ref={containerRef} className="flex-1 w-full min-h-0 overflow-hidden relative">
        <Editor
          height="100%"
          language={monacoLanguage}
          value={fileData.content}
          theme="vs-dark"
          onMount={handleEditorDidMount}
          options={{
            readOnly: true,
            fontSize: 13,
            fontFamily: "'JetBrains Mono', 'Fira Code', monospace",
            lineNumbers: "on",
            minimap: { enabled: true },
            scrollBeyondLastLine: false,
            automaticLayout: true,
            renderWhitespace: "selection",
            padding: { top: 12, bottom: 12 },
          }}
        />
      </div>
    </div>
  );
}
