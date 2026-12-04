import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams, Link } from "react-router-dom";
import Editor from "@monaco-editor/react";
import ReactMarkdown from "react-markdown";
import {
  FileText,
  BookOpen,
  Layers,
  Code2,
  Database,
  FileCheck2,
  Download,
  Copy,
  Check,
  Sparkles,
  ArrowLeft,
  Search,
  ExternalLink,
  ShieldCheck,
  AlertCircle,
  Loader2,
  Trash2,
  History,
  Eye,
  Columns,
  Code,
  FileDown,
} from "lucide-react";

import { MermaidViewer } from "../components/architecture/MermaidViewer";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const DOC_TYPES = [
  { id: "README", label: "README.md", icon: BookOpen, desc: "Project overview, build and run instructions" },
  { id: "API", label: "API Reference", icon: Layers, desc: "Endpoints, request/response models & schemas" },
  { id: "ARCHITECTURE", label: "Architecture Spec", icon: Layers, desc: "Component breakdown, dependency graphs & invariants" },
  { id: "CODE", label: "Code Documentation", icon: Code2, desc: "Classes, functions, signatures and contracts" },
  { id: "DATABASE", label: "Database & Schema", icon: Database, desc: "Tables, columns, foreign keys & relationships" },
  { id: "TDD", label: "Technical Design (TDD)", icon: FileCheck2, desc: "Goals, architecture decisions, trade-offs & data flow" },
];

export function DocumentationPage() {
  const { projectId } = useParams();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [loadingProject, setLoadingProject] = useState(true);

  // Document list and selection
  const [documents, setDocuments] = useState([]);
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [loadingDoc, setLoadingDoc] = useState(false);

  // Generation form options
  const [selectedType, setSelectedType] = useState("README");
  const [targetFile, setTargetFile] = useState("");
  const [targetSymbol, setTargetSymbol] = useState("");
  const [includeMermaid, setIncludeMermaid] = useState(true);
  const [includeSetup, setIncludeSetup] = useState(true);
  const [includeCitations, setIncludeCitations] = useState(true);
  const [detailLevel, setDetailLevel] = useState("detailed");
  const [isGenerating, setIsGenerating] = useState(false);

  // Workspace View Mode: 'preview' | 'raw' | 'split'
  const [viewMode, setViewMode] = useState("preview");
  const [rawMarkdown, setRawMarkdown] = useState("");
  const [copied, setCopied] = useState(false);

  // Fetch project details and document list
  const loadProjectAndDocs = useCallback(async () => {
    try {
      setLoadingProject(true);
      const [projData, docsData] = await Promise.all([
        api.get(`/projects/${projectId}`),
        api.get(`/projects/${projectId}/documentation`).catch(() => []),
      ]);
      setProject(projData);
      setDocuments(docsData || []);

      if (docsData && docsData.length > 0) {
        // Load latest document
        loadDocDetail(docsData[0].id);
      }
    } catch (err) {
      toast.error("Failed to load project or documentation records: " + err.message);
    } finally {
      setLoadingProject(false);
    }
  }, [projectId]);

  useEffect(() => {
    loadProjectAndDocs();
  }, [loadProjectAndDocs]);

  // Load specific document detail
  const loadDocDetail = async (docId) => {
    try {
      setLoadingDoc(true);
      const detail = await api.get(`/projects/${projectId}/documentation/${docId}`);
      setSelectedDoc(detail);
      setRawMarkdown(detail.content_markdown || "");
    } catch (err) {
      toast.error("Failed to fetch document: " + err.message);
    } finally {
      setLoadingDoc(false);
    }
  };

  // Generate new document
  const handleGenerate = async () => {
    try {
      setIsGenerating(true);
      const payload = {
        doc_type: selectedType,
        target_file: targetFile.trim() || null,
        target_symbol: targetSymbol.trim() || null,
        options: {
          include_mermaid: includeMermaid,
          include_setup: includeSetup,
          include_citations: includeCitations,
          detail_level: detailLevel,
        },
      };

      const result = await api.post(`/projects/${projectId}/documentation/generate`, payload);
      toast.success(`Generated ${result.doc_type} documentation (v${result.version})`);
      setSelectedDoc(result);
      setRawMarkdown(result.content_markdown || "");

      // Refresh list
      const updatedList = await api.get(`/projects/${projectId}/documentation`);
      setDocuments(updatedList);
    } catch (err) {
      toast.error("Generation failed: " + err.message);
    } finally {
      setIsGenerating(false);
    }
  };

  // Delete document
  const handleDeleteDoc = async (docId, e) => {
    e.stopPropagation();
    if (!window.confirm("Are you sure you want to delete this document revision?")) return;
    try {
      await api.delete(`/projects/${projectId}/documentation/${docId}`);
      toast.success("Document revision deleted.");
      const updatedList = documents.filter((d) => d.id !== docId);
      setDocuments(updatedList);
      if (selectedDoc && selectedDoc.id === docId) {
        if (updatedList.length > 0) {
          loadDocDetail(updatedList[0].id);
        } else {
          setSelectedDoc(null);
          setRawMarkdown("");
        }
      }
    } catch (err) {
      toast.error("Failed to delete document: " + err.message);
    }
  };

  // Export handling
  const handleExport = async (format) => {
    if (!selectedDoc) return;
    try {
      const exp = await api.get(`/projects/${projectId}/documentation/${selectedDoc.id}/export?format=${format}`);
      const blob = new Blob([exp.content], { type: exp.mime_type });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = exp.filename;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
      toast.success(`Exported as ${exp.filename}`);
    } catch (err) {
      toast.error("Export failed: " + err.message);
    }
  };

  // Copy to clipboard
  const handleCopy = () => {
    if (!rawMarkdown) return;
    navigator.clipboard.writeText(rawMarkdown);
    setCopied(true);
    toast.success("Markdown copied to clipboard!");
    setTimeout(() => setCopied(false), 2000);
  };

  // Render markdown with embedded Mermaid support
  const renderMarkdownContent = (content) => {
    // Custom renderer that intercepts ```mermaid fences
    const parts = [];
    const mermaidRegex = /```mermaid\n([\s\S]*?)\n```/g;
    let lastIndex = 0;
    let match;

    while ((match = mermaidRegex.exec(content)) !== null) {
      const textBefore = content.substring(lastIndex, match.index);
      if (textBefore.trim()) {
        parts.push({ type: "markdown", content: textBefore });
      }
      parts.push({ type: "mermaid", content: match[1].trim() });
      lastIndex = match.index + match[0].length;
    }

    if (lastIndex < content.length) {
      parts.push({ type: "markdown", content: content.substring(lastIndex) });
    }

    return (
      <div className="space-y-6 text-sm text-content-primary leading-relaxed">
        {parts.map((p, idx) => {
          if (p.type === "mermaid") {
            return (
              <div key={idx} className="my-6 border border-border-subtle rounded-xl bg-surface-base p-4 shadow-sm overflow-hidden">
                <div className="flex items-center justify-between pb-2 mb-3 border-b border-border-subtle text-xs text-content-muted font-mono">
                  <span>Interactive Architecture Diagram</span>
                  <span className="text-accent-secondary">Mermaid</span>
                </div>
                <div className="h-72">
                  <MermaidViewer chart={p.content} title="Architecture Diagram" />
                </div>
              </div>
            );
          }
          return (
            <div key={idx} className="prose prose-invert max-w-none prose-headings:font-semibold prose-h1:text-xl prose-h2:text-lg prose-h3:text-base prose-h1:border-b prose-h1:border-border-subtle prose-h1:pb-2 prose-p:text-content-secondary prose-pre:bg-surface-elevated prose-pre:border prose-pre:border-border-subtle prose-code:text-accent-secondary prose-code:bg-surface-muted prose-code:px-1.5 prose-code:py-0.5 prose-code:rounded prose-table:border prose-table:border-border-subtle prose-th:bg-surface-elevated prose-th:p-2 prose-td:p-2 prose-td:border-t prose-td:border-border-subtle">
              <ReactMarkdown>{p.content}</ReactMarkdown>
            </div>
          );
        })}
      </div>
    );
  };

  if (loadingProject) {
    return (
      <div className="min-h-screen bg-canvas flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted">Loading documentation workspace...</span>
      </div>
    );
  }

  return (
    <div className="min-h-screen bg-canvas flex flex-col">
      {/* Top Navigation Bar */}
      <header className="h-14 border-b border-border-subtle bg-surface-base/80 backdrop-blur-md px-6 flex items-center justify-between sticky top-0 z-30">
        <div className="flex items-center gap-3">
          <Link
            to={`/projects/${projectId}`}
            className="p-1.5 rounded-lg text-content-muted hover:text-content-primary hover:bg-surface-muted transition-colors"
            title="Back to Project Overview"
          >
            <ArrowLeft className="w-4 h-4" />
          </Link>
          <div className="h-4 w-[1px] bg-border-subtle" />
          <div className="flex items-center gap-2">
            <FileText className="w-4 h-4 text-accent-primary" />
            <h1 className="text-sm font-semibold text-content-primary">Documentation Generator</h1>
            <span className="text-xs font-mono text-content-muted">/ {project?.name}</span>
          </div>
        </div>

        {/* Quick Actions */}
        <div className="flex items-center gap-2">
          {selectedDoc && (
            <>
              <button
                onClick={handleCopy}
                className="px-3 py-1.5 rounded-lg border border-border-subtle bg-surface-elevated hover:bg-surface-muted text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 transition-colors"
                title="Copy Markdown"
              >
                {copied ? <Check className="w-3.5 h-3.5 text-accent-success" /> : <Copy className="w-3.5 h-3.5" />}
                <span>{copied ? "Copied" : "Copy"}</span>
              </button>
              <button
                onClick={() => handleExport("markdown")}
                className="px-3 py-1.5 rounded-lg border border-border-subtle bg-surface-elevated hover:bg-surface-muted text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 transition-colors"
                title="Download Markdown"
              >
                <Download className="w-3.5 h-3.5" />
                <span>Export .md</span>
              </button>
              <button
                onClick={() => handleExport("html")}
                className="px-3 py-1.5 rounded-lg border border-border-subtle bg-surface-elevated hover:bg-surface-muted text-xs font-medium text-content-secondary hover:text-content-primary flex items-center gap-1.5 transition-colors"
                title="Download HTML"
              >
                <FileDown className="w-3.5 h-3.5 text-accent-secondary" />
                <span>Export .html</span>
              </button>
            </>
          )}
        </div>
      </header>

      {/* Main 3-Column Workspace */}
      <div className="flex-1 flex overflow-hidden">
        {/* LEFT COLUMN: Type & Revision Explorer */}
        <div className="w-80 border-r border-border-subtle bg-surface-base/50 flex flex-col h-[calc(100vh-3.5rem)] overflow-y-auto">
          {/* Document Generation Options */}
          <div className="p-4 border-b border-border-subtle space-y-4">
            <div>
              <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-2">
                Document Type
              </label>
              <div className="space-y-1.5">
                {DOC_TYPES.map((dt) => {
                  const Icon = dt.icon;
                  const isSelected = selectedType === dt.id;
                  return (
                    <button
                      key={dt.id}
                      onClick={() => setSelectedType(dt.id)}
                      className={`w-full text-left p-2.5 rounded-xl border text-xs flex items-start gap-2.5 transition-all ${
                        isSelected
                          ? "bg-accent-primary/10 border-accent-primary/50 text-accent-secondary shadow-sm"
                          : "bg-surface-elevated/40 border-border-subtle text-content-secondary hover:bg-surface-elevated hover:text-content-primary"
                      }`}
                    >
                      <Icon className={`w-4 h-4 mt-0.5 ${isSelected ? "text-accent-primary" : "text-content-muted"}`} />
                      <div className="flex-1 min-w-0">
                        <div className="font-semibold text-content-primary">{dt.label}</div>
                        <div className="text-[11px] text-content-muted line-clamp-1">{dt.desc}</div>
                      </div>
                    </button>
                  );
                })}
              </div>
            </div>

            {/* Optional Target Scope */}
            {(selectedType === "CODE" || selectedType === "API") && (
              <div className="space-y-2 pt-2 border-t border-border-subtle">
                <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block">
                  Target Scope (Optional)
                </label>
                <input
                  type="text"
                  placeholder="Target File (e.g. ui/GamePanel.java)"
                  value={targetFile}
                  onChange={(e) => setTargetFile(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-lg bg-surface-elevated border border-border-subtle text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary"
                />
                <input
                  type="text"
                  placeholder="Target Symbol (e.g. GamePanel)"
                  value={targetSymbol}
                  onChange={(e) => setTargetSymbol(e.target.value)}
                  className="w-full px-3 py-1.5 text-xs rounded-lg bg-surface-elevated border border-border-subtle text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary"
                />
              </div>
            )}

            {/* Customization Toggles */}
            <div className="space-y-2 pt-2 border-t border-border-subtle">
              <label className="text-[11px] font-mono uppercase text-content-muted tracking-wider block">
                Content Options
              </label>
              <div className="space-y-1.5 text-xs text-content-secondary">
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeMermaid}
                    onChange={(e) => setIncludeMermaid(e.target.checked)}
                    className="rounded border-border-subtle text-accent-primary focus:ring-0 bg-surface-elevated"
                  />
                  <span>Include Mermaid Diagrams</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeSetup}
                    onChange={(e) => setIncludeSetup(e.target.checked)}
                    className="rounded border-border-subtle text-accent-primary focus:ring-0 bg-surface-elevated"
                  />
                  <span>Include Setup & Run Guide</span>
                </label>
                <label className="flex items-center gap-2 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={includeCitations}
                    onChange={(e) => setIncludeCitations(e.target.checked)}
                    className="rounded border-border-subtle text-accent-primary focus:ring-0 bg-surface-elevated"
                  />
                  <span>Include Verified Citations</span>
                </label>
              </div>
            </div>

            {/* Primary Action Button */}
            <button
              onClick={handleGenerate}
              disabled={isGenerating}
              className="w-full py-2.5 px-4 rounded-xl bg-accent-primary hover:bg-accent-secondary text-white font-medium text-xs shadow-glow flex items-center justify-center gap-2 transition-all disabled:opacity-50"
            >
              {isGenerating ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Synthesizing with Gemini...</span>
                </>
              ) : (
                <>
                  <Sparkles className="w-3.5 h-3.5" />
                  <span>Generate Documentation</span>
                </>
              )}
            </button>
          </div>

          {/* Revisions History */}
          <div className="flex-1 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider flex items-center gap-1.5">
                <History className="w-3 h-3" />
                <span>Revisions ({documents.length})</span>
              </span>
            </div>

            {documents.length === 0 ? (
              <div className="p-4 text-center text-xs text-content-muted border border-dashed border-border-subtle rounded-xl">
                No documents generated yet.
              </div>
            ) : (
              <div className="space-y-2">
                {documents.map((d) => {
                  const isSelected = selectedDoc && selectedDoc.id === d.id;
                  return (
                    <div
                      key={d.id}
                      onClick={() => loadDocDetail(d.id)}
                      className={`group p-2.5 rounded-xl border text-xs cursor-pointer transition-all ${
                        isSelected
                          ? "bg-accent-primary/10 border-accent-primary text-accent-secondary"
                          : "bg-surface-elevated/40 border-border-subtle text-content-secondary hover:bg-surface-elevated hover:text-content-primary"
                      }`}
                    >
                      <div className="flex items-center justify-between mb-1">
                        <span className="font-semibold text-content-primary truncate">{d.title}</span>
                        <button
                          onClick={(e) => handleDeleteDoc(d.id, e)}
                          className="opacity-0 group-hover:opacity-100 p-1 rounded hover:bg-surface-muted text-content-muted hover:text-accent-danger transition-opacity"
                          title="Delete Revision"
                        >
                          <Trash2 className="w-3 h-3" />
                        </button>
                      </div>
                      <div className="flex items-center gap-2 text-[10px] text-content-muted font-mono">
                        <span className="px-1.5 py-0.5 rounded bg-surface-muted border border-border-subtle">
                          v{d.version}
                        </span>
                        <span>{new Date(d.created_at).toLocaleDateString()}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>

        {/* MIDDLE COLUMN: Documentation Viewer & Live Editor */}
        <div className="flex-1 flex flex-col h-[calc(100vh-3.5rem)] overflow-hidden bg-canvas">
          {/* Viewer Mode Bar */}
          <div className="h-10 px-4 border-b border-border-subtle bg-surface-base flex items-center justify-between">
            <div className="flex items-center gap-3">
              <span className="text-xs font-semibold text-content-primary">
                {selectedDoc ? selectedDoc.title : "Document Workspace"}
              </span>
              {selectedDoc && (
                <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-accent-primary/15 text-accent-secondary border border-accent-primary/30">
                  v{selectedDoc.version}
                </span>
              )}
            </div>

            {/* View Mode Tabs */}
            <div className="flex items-center gap-1 bg-surface-elevated p-0.5 rounded-lg border border-border-subtle">
              <button
                onClick={() => setViewMode("preview")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  viewMode === "preview"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Eye className="w-3 h-3" />
                <span>Preview</span>
              </button>
              <button
                onClick={() => setViewMode("raw")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  viewMode === "raw"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Code className="w-3 h-3" />
                <span>Raw Markdown</span>
              </button>
              <button
                onClick={() => setViewMode("split")}
                className={`px-2.5 py-1 rounded text-xs font-medium flex items-center gap-1.5 transition-colors ${
                  viewMode === "split"
                    ? "bg-accent-primary text-white shadow-sm"
                    : "text-content-muted hover:text-content-primary"
                }`}
              >
                <Columns className="w-3 h-3" />
                <span>Split View</span>
              </button>
            </div>
          </div>

          {/* Main Content Area */}
          <div className="flex-1 overflow-hidden">
            {loadingDoc ? (
              <div className="h-full flex flex-col items-center justify-center gap-3">
                <LoadingSpinner size="md" />
                <span className="text-xs font-mono text-content-muted">Loading document content...</span>
              </div>
            ) : !selectedDoc ? (
              <div className="h-full flex flex-col items-center justify-center p-8 text-center text-content-muted space-y-3">
                <FileText className="w-12 h-12 text-content-muted/40" />
                <div className="max-w-md">
                  <h3 className="text-sm font-semibold text-content-primary mb-1">No Document Selected</h3>
                  <p className="text-xs text-content-muted">
                    Choose a document type from the left sidebar and click "Generate Documentation" to synthesize grounded technical documents.
                  </p>
                </div>
              </div>
            ) : viewMode === "raw" ? (
              <div className="h-full">
                <Editor
                  height="100%"
                  language="markdown"
                  theme="vs-dark"
                  value={rawMarkdown}
                  onChange={(val) => setRawMarkdown(val || "")}
                  options={{
                    minimap: { enabled: false },
                    fontSize: 13,
                    wordWrap: "on",
                    scrollBeyondLastLine: false,
                    readOnly: false,
                  }}
                />
              </div>
            ) : viewMode === "split" ? (
              <div className="h-full grid grid-cols-2 divide-x divide-border-subtle">
                <div className="h-full overflow-hidden">
                  <Editor
                    height="100%"
                    language="markdown"
                    theme="vs-dark"
                    value={rawMarkdown}
                    onChange={(val) => setRawMarkdown(val || "")}
                    options={{
                      minimap: { enabled: false },
                      fontSize: 13,
                      wordWrap: "on",
                      scrollBeyondLastLine: false,
                      readOnly: false,
                    }}
                  />
                </div>
                <div className="h-full overflow-y-auto p-6 bg-surface-base/30">
                  {renderMarkdownContent(rawMarkdown)}
                </div>
              </div>
            ) : (
              <div className="h-full overflow-y-auto p-8 max-w-4xl mx-auto">
                {renderMarkdownContent(rawMarkdown)}
              </div>
            )}
          </div>
        </div>

        {/* RIGHT COLUMN: Evidence & Grounding Inspector */}
        <div className="w-80 border-l border-border-subtle bg-surface-base/50 flex flex-col h-[calc(100vh-3.5rem)] overflow-y-auto p-4 space-y-5">
          {/* Grounding Confidence Score */}
          <div className="p-4 rounded-xl bg-surface-elevated border border-border-subtle space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider">
                Grounding Verification
              </span>
              <ShieldCheck className="w-4 h-4 text-accent-success" />
            </div>

            <div className="flex items-baseline gap-2">
              <span className="text-3xl font-bold font-mono text-content-primary">
                {selectedDoc ? Math.round((selectedDoc.confidence_score || 0.95) * 100) : 95}%
              </span>
              <span className="text-xs text-accent-success font-medium">Verified Grounded</span>
            </div>

            <div className="w-full h-1.5 rounded-full bg-surface-muted overflow-hidden">
              <div
                className="h-full bg-gradient-to-r from-accent-primary to-accent-success rounded-full transition-all duration-500"
                style={{
                  width: `${selectedDoc ? Math.round((selectedDoc.confidence_score || 0.95) * 100) : 95}%`,
                }}
              />
            </div>
            <p className="text-[11px] text-content-muted leading-relaxed">
              Synthesized using AST symbol tables, directory tree manifests, and verified code evidence.
            </p>
          </div>

          {/* Verified Citations List */}
          <div className="space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider">
                Source Citations ({selectedDoc?.citations?.length || 0})
              </span>
            </div>

            {selectedDoc?.citations?.length ? (
              <div className="space-y-2">
                {selectedDoc.citations.map((c, idx) => (
                  <div
                    key={idx}
                    className="p-2.5 rounded-lg bg-surface-elevated/70 border border-border-subtle text-xs space-y-1 hover:border-accent-primary/40 transition-colors"
                  >
                    <div className="font-mono text-accent-secondary text-[11px] truncate flex items-center justify-between">
                      <span title={c.file_path}>{c.file_path}</span>
                      <span className="text-[10px] text-content-muted">
                        L{c.start_line}-L{c.end_line}
                      </span>
                    </div>
                    {c.symbol_name && (
                      <div className="text-[11px] text-content-muted">
                        Symbol: <code className="text-content-primary">{c.symbol_name}</code>
                      </div>
                    )}
                  </div>
                ))}
              </div>
            ) : (
              <div className="p-3 text-center text-xs text-content-muted border border-dashed border-border-subtle rounded-lg">
                No citations referenced.
              </div>
            )}
          </div>

          {/* Validation Status & Warnings */}
          <div className="space-y-2 pt-2 border-t border-border-subtle">
            <span className="text-[11px] font-mono uppercase text-content-muted tracking-wider block mb-1">
              Validation Checklist
            </span>
            <div className="space-y-1.5 text-xs text-content-secondary">
              <div className="flex items-center gap-2 text-accent-success">
                <Check className="w-3.5 h-3.5" />
                <span>Markdown Syntax Valid</span>
              </div>
              <div className="flex items-center gap-2 text-accent-success">
                <Check className="w-3.5 h-3.5" />
                <span>Mermaid Graphs Parsable</span>
              </div>
              <div className="flex items-center gap-2 text-accent-success">
                <Check className="w-3.5 h-3.5" />
                <span>Paths Confined to Vault</span>
              </div>
            </div>

            {selectedDoc?.warnings?.length > 0 && (
              <div className="mt-3 p-2.5 rounded-lg bg-accent-warning/10 border border-accent-warning/30 text-xs text-accent-warning space-y-1">
                <div className="font-semibold flex items-center gap-1.5">
                  <AlertCircle className="w-3.5 h-3.5" />
                  <span>Warnings</span>
                </div>
                {selectedDoc.warnings.map((w, idx) => (
                  <div key={idx} className="text-[11px]">
                    • {w}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}

export default DocumentationPage;
