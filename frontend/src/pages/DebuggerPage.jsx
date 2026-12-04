import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams, Link } from "react-router-dom";
import Editor from "@monaco-editor/react";
import ReactMarkdown from "react-markdown";
import {
  Bug,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  RotateCcw,
  Sparkles,
  ArrowLeft,
  Search,
  Filter,
  Play,
  FileCode2,
  Code2,
  Terminal,
  ShieldCheck,
  ShieldAlert,
  Loader2,
  Flame,
  CheckCircle,
  ExternalLink,
  HelpCircle,
  Cpu,
} from "lucide-react";

import { DiffViewer } from "../components/debugger/DiffViewer";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

export function DebuggerPage() {
  const { projectId } = useParams();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [loadingProject, setLoadingProject] = useState(true);

  // Debugger Metrics
  const [metrics, setMetrics] = useState({
    total_issues: 0,
    critical: 0,
    high: 0,
    medium: 0,
    low: 0,
    issues_fixed: 0,
    pending_fixes: 0,
  });

  // Left sidebar tabs & state
  const [activeTab, setActiveTab] = useState("issues"); // "issues" | "stacktrace" | "tests"
  const [issues, setIssues] = useState([]);
  const [selectedIssue, setSelectedIssue] = useState(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [severityFilter, setSeverityFilter] = useState("ALL");

  // Stacktrace state
  const [rawStacktrace, setRawStacktrace] = useState(
    'Exception in thread "main" java.lang.NullPointerException: playerCar is null\n\tat ui.GamePanel.updateGame(GamePanel.java:145)\n\tat ui.GamePanel.onTick(GamePanel.java:82)'
  );
  const [stacktraceResult, setStacktraceResult] = useState(null);
  const [isAnalyzingStack, setIsAnalyzingStack] = useState(false);

  // Center editor view state
  const [activeView, setActiveView] = useState("source"); // "source" | "diff"
  const [activeFilePath, setActiveFilePath] = useState("");
  const [sourceCode, setSourceCode] = useState("");
  const [selectedLine, setSelectedLine] = useState(1);
  const [fileContentError, setFileContentError] = useState(null);
  const [isLoadingFile, setIsLoadingFile] = useState(false);
  const editorRef = useRef(null);

  // Patch & AI Assistant state
  const [activePatch, setActivePatch] = useState(null);
  const [aiExplanation, setAiExplanation] = useState(null);
  const [isAnalyzingStatic, setIsAnalyzingStatic] = useState(false);
  const [isExplaining, setIsExplaining] = useState(false);
  const [isGeneratingFix, setIsGeneratingFix] = useState(false);
  const [isApplyingFix, setIsApplyingFix] = useState(false);
  const [isRollingBack, setIsRollingBack] = useState(false);

  // Test Runner state
  const [testPreview, setTestPreview] = useState(null);
  const [testCommand, setTestCommand] = useState("pytest");
  const [userConfirmedTest, setUserConfirmedTest] = useState(false);
  const [isRunningTests, setIsRunningTests] = useState(false);
  const [testResult, setTestResult] = useState(null);

  // Load project details
  useEffect(() => {
    async function fetchProject() {
      try {
        setLoadingProject(true);
        const data = await api.get(`/projects/${projectId}`);
        setProject(data);
      } catch (err) {
        toast.error("Failed to load project details.");
      } finally {
        setLoadingProject(false);
      }
    }
    fetchProject();
  }, [projectId]);

  // Load debugger metrics & issues
  const loadMetricsAndIssues = useCallback(async () => {
    try {
      const [mRes, iRes] = await Promise.all([
        api.get(`/projects/${projectId}/debugger/metrics`).catch(() => ({})),
        api.get(`/projects/${projectId}/debugger/issues`).catch(() => []),
      ]);
      if (mRes) setMetrics(mRes);
      if (Array.isArray(iRes)) {
        setIssues(iRes);
        if (iRes.length > 0 && !selectedIssue) {
          selectIssue(iRes[0]);
        }
      }
    } catch (err) {
      console.error("Error loading metrics/issues:", err);
    }
  }, [projectId]);

  useEffect(() => {
    loadMetricsAndIssues();
  }, [loadMetricsAndIssues]);

  // Load file content when active file changes
  const loadFileContent = useCallback(async (path, line = 1) => {
    if (!path) return;
    setIsLoadingFile(true);
    setFileContentError(null);
    try {
      const data = await api.get(`/projects/${projectId}/files/content?path=${encodeURIComponent(path)}`);
      setSourceCode(data.content || "");
      setActiveFilePath(path);
      setSelectedLine(line);
      setFileContentError(null);
      if (editorRef.current) {
        editorRef.current.revealLineInCenter(line);
        editorRef.current.setPosition({ lineNumber: line, column: 1 });
      }
    } catch (err) {
      const msg = err.message || (err.data && err.data.error && err.data.error.message) || "Unable to load file content from backend storage.";
      setFileContentError(msg);
      setSourceCode("");
      setActiveFilePath(path);
      setSelectedLine(line);
    } finally {
      setIsLoadingFile(false);
    }
  }, [projectId]);

  // Handle selecting an issue
  const selectIssue = (issue) => {
    setSelectedIssue(issue);
    setActivePatch(null);
    setActiveView("source");
    if (issue.file_path) {
      loadFileContent(issue.file_path, issue.start_line);
    }
    // Auto-fetch AI explanation if available
    explainIssue(issue);
  };

  // Run static analysis
  const runStaticAnalysis = async () => {
    try {
      setIsAnalyzingStatic(true);
      const res = await api.post(`/projects/${projectId}/debugger/analyze`, {
        severity_threshold: "LOW",
      });
      toast.success(`Static analysis complete: ${res.total_issues} issues identified.`);
      await loadMetricsAndIssues();
      if (res.issues && res.issues.length > 0) {
        selectIssue(res.issues[0]);
      }
    } catch (err) {
      toast.error(err.message || "Static analysis failed.");
    } finally {
      setIsAnalyzingStatic(false);
    }
  };

  // Analyze stack trace
  const analyzeStacktrace = async () => {
    if (!rawStacktrace.trim()) {
      toast.error("Please paste a stack trace first.");
      return;
    }
    try {
      setIsAnalyzingStack(true);
      const res = await api.post(`/projects/${projectId}/debugger/stacktrace/analyze`, {
        stacktrace_text: rawStacktrace,
      });
      setStacktraceResult(res);
      toast.success(`Stack trace analyzed: identified ${res.error_type}.`);
      if (res.primary_frame) {
        loadFileContent(res.primary_frame.file_path, res.primary_frame.line_number);
        // Also explain via Gemini
        explainStacktrace(res);
      }
    } catch (err) {
      toast.error(err.message || "Failed to analyze stack trace.");
    } finally {
      setIsAnalyzingStack(false);
    }
  };

  // Grounded AI Bug Explanation for Issue
  const explainIssue = async (issue) => {
    try {
      setIsExplaining(true);
      const res = await api.post(`/projects/${projectId}/debugger/explain`, {
        issue_id: issue.id,
        file_path: issue.file_path,
        line_number: issue.start_line,
        query: `Analyze root cause and provide recommended fix for: ${issue.title}`,
      });
      setAiExplanation(res);
    } catch (err) {
      console.error("AI explanation error:", err);
    } finally {
      setIsExplaining(false);
    }
  };

  // Grounded AI Bug Explanation for Stack Trace
  const explainStacktrace = async (analysis) => {
    try {
      setIsExplaining(true);
      const res = await api.post(`/projects/${projectId}/debugger/explain`, {
        stacktrace_text: rawStacktrace,
        file_path: analysis.primary_frame?.file_path,
        line_number: analysis.primary_frame?.line_number,
        query: `Explain root cause and provide solution for: ${analysis.root_cause_summary}`,
      });
      setAiExplanation(res);
    } catch (err) {
      console.error("AI explanation error:", err);
    } finally {
      setIsExplaining(false);
    }
  };

  // Generate surgical fix patch
  const generateFix = async () => {
    const targetFile = selectedIssue ? selectedIssue.file_path : activeFilePath;
    const targetLine = selectedIssue ? selectedIssue.start_line : selectedLine;
    const errorContext = selectedIssue ? `${selectedIssue.title}\n${selectedIssue.description || ""}` : (stacktraceResult?.root_cause_summary || "Fix defect");

    if (!targetFile) {
      toast.error("No target file selected for patch generation.");
      return;
    }

    try {
      setIsGeneratingFix(true);
      const patch = await api.post(`/projects/${projectId}/debugger/fixes/generate`, {
        issue_id: selectedIssue?.id,
        file_path: targetFile,
        line_number: targetLine,
        error_context: errorContext,
      });
      setActivePatch(patch);
      setActiveView("diff");
      toast.success("Surgical fix generated. Review the diff before approving.");
    } catch (err) {
      toast.error(err.message || "Failed to generate fix patch.");
    } finally {
      setIsGeneratingFix(false);
    }
  };

  // Approve & Apply Fix
  const approveAndApplyFix = async (patchId) => {
    try {
      setIsApplyingFix(true);
      const res = await api.post(`/projects/${projectId}/debugger/fixes/${patchId}/approve`, {});
      toast.success(`Patch applied successfully! Backup saved to: ${res.backup_reference}`);
      setActivePatch((prev) => (prev ? { ...prev, approval_status: "APPROVED" } : null));
      await loadMetricsAndIssues();
      // Reload updated file content
      if (activeFilePath) {
        loadFileContent(activeFilePath, selectedLine);
      }
    } catch (err) {
      toast.error(err.message || "Failed to apply fix patch.");
    } finally {
      setIsApplyingFix(false);
    }
  };

  // Reject Fix
  const rejectFix = async (patchId) => {
    try {
      await api.post(`/projects/${projectId}/debugger/fixes/${patchId}/reject`, {});
      toast.info("Patch rejected.");
      setActivePatch((prev) => (prev ? { ...prev, approval_status: "REJECTED" } : null));
    } catch (err) {
      toast.error("Failed to reject patch.");
    }
  };

  // Rollback Fix
  const rollbackFix = async (patchId) => {
    try {
      setIsRollingBack(true);
      const res = await api.post(`/projects/${projectId}/debugger/fixes/${patchId}/rollback`, {});
      toast.success("Patch rolled back from backup copy successfully.");
      setActivePatch((prev) => (prev ? { ...prev, approval_status: "ROLLED_BACK" } : null));
      await loadMetricsAndIssues();
      if (activeFilePath) {
        loadFileContent(activeFilePath, selectedLine);
      }
    } catch (err) {
      toast.error(err.message || "Rollback failed.");
    } finally {
      setIsRollingBack(false);
    }
  };

  // Discover / Preview Tests
  const loadTestPreview = async () => {
    try {
      const res = await api.post(`/projects/${projectId}/debugger/tests/preview`, {});
      setTestPreview(res);
      if (res.proposed_command) {
        setTestCommand(res.proposed_command);
      }
    } catch (err) {
      console.error("Test preview error:", err);
    }
  };

  // Execute Regression Tests
  const executeTests = async () => {
    if (!userConfirmedTest) {
      toast.error("Please confirm user authorization before executing test commands.");
      return;
    }
    try {
      setIsRunningTests(true);
      const res = await api.post(`/projects/${projectId}/debugger/tests/execute`, {
        command: testCommand,
        user_confirmed: true,
      });
      setTestResult(res);
      if (res.status === "PASSED") {
        toast.success(`Regression tests passed in ${res.duration_ms}ms.`);
      } else {
        toast.warning(`Regression tests finished with status: ${res.status}`);
      }
    } catch (err) {
      toast.error(err.message || "Test execution failed.");
    } finally {
      setIsRunningTests(false);
    }
  };

  // Filter issues
  const filteredIssues = issues.filter((i) => {
    const matchesSearch =
      i.title.toLowerCase().includes(searchQuery.toLowerCase()) ||
      i.file_path.toLowerCase().includes(searchQuery.toLowerCase());
    const matchesSeverity = severityFilter === "ALL" || i.severity === severityFilter;
    return matchesSearch && matchesSeverity;
  });

  const getSeverityBadge = (sev) => {
    switch (sev) {
      case "CRITICAL":
        return "bg-rose-500/10 text-rose-400 border-rose-500/20";
      case "HIGH":
        return "bg-orange-500/10 text-orange-400 border-orange-500/20";
      case "MEDIUM":
        return "bg-amber-500/10 text-amber-400 border-amber-500/20";
      case "LOW":
        return "bg-blue-500/10 text-blue-400 border-blue-500/20";
      default:
        return "bg-zinc-500/10 text-zinc-400 border-zinc-500/20";
    }
  };

  const getMonacoLang = (path) => {
    if (!path) return "plaintext";
    const ext = path.split(".").pop().toLowerCase();
    switch (ext) {
      case "java": return "java";
      case "py": return "python";
      case "js":
      case "jsx": return "javascript";
      case "ts":
      case "tsx": return "typescript";
      case "sql": return "sql";
      default: return "plaintext";
    }
  };

  if (loadingProject) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-canvas">
        <LoadingSpinner size="lg" />
        <span className="mt-3 text-xs font-mono text-content-muted">Initializing Debugger Workspace...</span>
      </div>
    );
  }

  return (
    <div className="flex flex-col h-[calc(100vh-64px)] bg-canvas overflow-hidden">
      {/* Top Header Bar */}
      <header className="flex items-center justify-between px-5 py-3 bg-surface-raised border-b border-border-subtle shrink-0">
        <div className="flex items-center gap-4">
          <Link
            to={`/projects/${projectId}`}
            className="flex items-center gap-1.5 text-xs font-medium text-content-muted hover:text-content-main transition-colors"
          >
            <ArrowLeft className="w-3.5 h-3.5" />
            Back to Project
          </Link>

          <div className="h-4 w-px bg-border-subtle" />

          <div className="flex items-center gap-2">
            <Bug className="w-4 h-4 text-accent" />
            <span className="font-semibold text-sm text-content-main">AI Debugger & Fix Resolution</span>
            <span className="text-xs px-2 py-0.5 rounded bg-surface-sunken text-content-muted font-mono border border-border-subtle">
              {project?.name || "Repository"}
            </span>
          </div>
        </div>

        {/* Severity Metrics Chips & Quick Actions */}
        <div className="flex items-center gap-3">
          <div className="hidden lg:flex items-center gap-2 text-xs">
            {metrics.critical > 0 && (
              <span className="px-2 py-0.5 rounded-full font-medium bg-rose-500/10 text-rose-400 border border-rose-500/20">
                {metrics.critical} Critical
              </span>
            )}
            {metrics.high > 0 && (
              <span className="px-2 py-0.5 rounded-full font-medium bg-orange-500/10 text-orange-400 border border-orange-500/20">
                {metrics.high} High
              </span>
            )}
            {metrics.medium > 0 && (
              <span className="px-2 py-0.5 rounded-full font-medium bg-amber-500/10 text-amber-400 border border-amber-500/20">
                {metrics.medium} Medium
              </span>
            )}
            {metrics.issues_fixed > 0 && (
              <span className="px-2 py-0.5 rounded-full font-medium bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
                {metrics.issues_fixed} Fixed
              </span>
            )}
          </div>

          <button
            onClick={runStaticAnalysis}
            disabled={isAnalyzingStatic}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium text-white bg-accent hover:bg-accent/90 disabled:opacity-50 rounded shadow-sm transition-colors"
          >
            {isAnalyzingStatic ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
            Run Static Audit
          </button>
        </div>
      </header>

      {/* Main 3-Column Layout */}
      <div className="flex-1 flex overflow-hidden">
        {/* Left Column: Explorer (Issues, Stacktrace, Tests) */}
        <div className="w-80 md:w-96 flex flex-col bg-surface-raised border-r border-border-subtle shrink-0">
          {/* Navigation Tabs */}
          <div className="flex border-b border-border-subtle bg-surface-sunken">
            <button
              onClick={() => setActiveTab("issues")}
              className={`flex-1 py-2.5 text-xs font-medium text-center transition-colors border-b-2 ${
                activeTab === "issues"
                  ? "border-accent text-accent bg-surface-raised font-semibold"
                  : "border-transparent text-content-muted hover:text-content-main"
              }`}
            >
              Detected Issues ({issues.length})
            </button>
            <button
              onClick={() => setActiveTab("stacktrace")}
              className={`flex-1 py-2.5 text-xs font-medium text-center transition-colors border-b-2 ${
                activeTab === "stacktrace"
                  ? "border-accent text-accent bg-surface-raised font-semibold"
                  : "border-transparent text-content-muted hover:text-content-main"
              }`}
            >
              Stack Trace
            </button>
            <button
              onClick={() => {
                setActiveTab("tests");
                loadTestPreview();
              }}
              className={`flex-1 py-2.5 text-xs font-medium text-center transition-colors border-b-2 ${
                activeTab === "tests"
                  ? "border-accent text-accent bg-surface-raised font-semibold"
                  : "border-transparent text-content-muted hover:text-content-main"
              }`}
            >
              Test Suites
            </button>
          </div>

          {/* TAB 1: ISSUES LIST */}
          {activeTab === "issues" && (
            <div className="flex-1 flex flex-col overflow-hidden">
              {/* Search & Filter */}
              <div className="p-3 border-b border-border-subtle space-y-2">
                <div className="relative">
                  <Search className="w-3.5 h-3.5 absolute left-2.5 top-2.5 text-content-muted" />
                  <input
                    type="text"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search issues by name or file..."
                    className="w-full pl-8 pr-3 py-1.5 bg-surface-sunken border border-border-subtle rounded text-xs text-content-main placeholder:text-content-muted focus:outline-none focus:border-accent"
                  />
                </div>
                {/* Severity Pills */}
                <div className="flex gap-1.5 overflow-x-auto text-[11px]">
                  {["ALL", "CRITICAL", "HIGH", "MEDIUM", "LOW"].map((sev) => (
                    <button
                      key={sev}
                      onClick={() => setSeverityFilter(sev)}
                      className={`px-2 py-0.5 rounded border transition-colors ${
                        severityFilter === sev
                          ? "bg-accent/15 text-accent border-accent/30 font-semibold"
                          : "bg-surface-sunken text-content-muted border-border-subtle hover:text-content-main"
                      }`}
                    >
                      {sev}
                    </button>
                  ))}
                </div>
              </div>

              {/* Issues Scrollable List */}
              <div className="flex-1 overflow-y-auto p-2 space-y-2">
                {filteredIssues.length === 0 ? (
                  <div className="text-center py-10 px-4 text-content-muted text-xs">
                    <CheckCircle className="w-8 h-8 mx-auto text-emerald-400/80 mb-2" />
                    <p className="font-medium text-content-main">No issues found.</p>
                    <p className="mt-1 text-[11px]">Run a static audit or paste a stack trace to diagnose bugs.</p>
                  </div>
                ) : (
                  filteredIssues.map((issue) => {
                    const isSelected = selectedIssue?.id === issue.id;
                    return (
                      <div
                        key={issue.id}
                        onClick={() => selectIssue(issue)}
                        className={`p-3 rounded-lg border cursor-pointer transition-all ${
                          isSelected
                            ? "bg-accent/10 border-accent/40 shadow-sm"
                            : "bg-surface-sunken/40 hover:bg-surface-sunken border-border-subtle"
                        }`}
                      >
                        <div className="flex items-center justify-between gap-2 mb-1">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${getSeverityBadge(issue.severity)}`}>
                              {issue.severity}
                            </span>
                            {issue.evidence?.finding_kind === "CONFIRMED_DEFECT" && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-rose-500/10 text-rose-400 border border-rose-500/20 font-medium">
                                Confirmed Defect
                              </span>
                            )}
                            {issue.evidence?.finding_kind === "HEURISTIC_WARNING" && (
                              <span className="px-1.5 py-0.5 rounded text-[10px] bg-amber-500/10 text-amber-400 border border-amber-500/20 font-medium">
                                Heuristic Warning
                              </span>
                            )}
                          </div>
                          <span className="text-[11px] font-mono text-content-muted">
                            Line {issue.start_line}
                          </span>
                        </div>
                        <h4 className="text-xs font-medium text-content-main line-clamp-1">{issue.title}</h4>
                        <div className="flex items-center justify-between mt-2 text-[11px] text-content-muted font-mono">
                          <span className="truncate max-w-[180px]">{issue.file_path}</span>
                          <span className={`px-1.5 py-0.5 rounded text-[10px] ${
                            issue.status === "PATCHED" ? "text-emerald-400 bg-emerald-500/10" : "text-amber-400 bg-amber-500/10"
                          }`}>
                            {issue.status}
                          </span>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </div>
          )}

          {/* TAB 2: STACK TRACE PARSER */}
          {activeTab === "stacktrace" && (
            <div className="flex-1 flex flex-col p-3 overflow-y-auto space-y-3">
              <label className="text-xs font-semibold text-content-main flex items-center justify-between">
                <span>Raw Stack Trace</span>
                <span className="text-[11px] text-content-muted font-normal">Java, Python, JS/Node</span>
              </label>
              <textarea
                value={rawStacktrace}
                onChange={(e) => setRawStacktrace(e.target.value)}
                rows={6}
                placeholder="Paste runtime stack trace here..."
                className="w-full p-2 bg-surface-sunken border border-border-subtle rounded font-mono text-[11px] text-content-main placeholder:text-content-muted focus:outline-none focus:border-accent resize-none"
              />
              <button
                onClick={analyzeStacktrace}
                disabled={isAnalyzingStack}
                className="w-full flex items-center justify-center gap-1.5 py-2 text-xs font-semibold text-white bg-accent hover:bg-accent/90 disabled:opacity-50 rounded transition-colors shadow-sm"
              >
                {isAnalyzingStack ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                Analyze Stack Trace
              </button>

              {stacktraceResult && (
                <div className="mt-3 p-3 bg-surface-sunken border border-border-subtle rounded-lg space-y-2">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-rose-400">{stacktraceResult.error_type}</span>
                    <span className="text-[11px] font-mono text-content-muted">
                      {stacktraceResult.matched_frames?.length || 0} frames
                    </span>
                  </div>
                  <p className="text-xs text-content-subtle leading-relaxed">
                    {stacktraceResult.root_cause_summary}
                  </p>

                  <div className="mt-2 space-y-1.5">
                    <div className="text-[11px] font-semibold text-content-muted">Matched Frames:</div>
                    {stacktraceResult.matched_frames?.map((f, idx) => (
                      <div
                        key={idx}
                        onClick={() => f.is_internal && loadFileContent(f.file_path, f.line_number)}
                        className={`p-2 rounded text-xs border font-mono transition-colors ${
                          f.is_internal
                            ? "bg-surface-raised hover:bg-accent/10 border-border-subtle cursor-pointer text-content-main"
                            : "bg-surface-sunken/60 border-transparent text-content-muted"
                        }`}
                      >
                        <div className="flex items-center justify-between">
                          <span className="font-semibold truncate max-w-[190px]">{f.file_path}:{f.line_number}</span>
                          <span className="text-[10px] text-accent">{f.method_name}()</span>
                        </div>
                        {f.source_snippet && (
                          <div className="mt-1 text-[11px] text-content-muted truncate bg-canvas/60 px-1.5 py-0.5 rounded">
                            {f.source_snippet}
                          </div>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          )}

          {/* TAB 3: REGRESSION TEST RUNNER */}
          {activeTab === "tests" && (
            <div className="flex-1 flex flex-col p-3 overflow-y-auto space-y-3">
              <div className="text-xs font-semibold text-content-main">Regression Test Discovery</div>
              {testPreview ? (
                <div className="space-y-3">
                  {/* Sandbox Isolation & Security Status Banner */}
                  {!testPreview.sandbox_available ? (
                    <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-amber-200 text-xs space-y-2">
                      <div className="flex items-center gap-1.5 font-semibold text-amber-300">
                        <ShieldAlert className="w-4 h-4 text-amber-400 shrink-0" />
                        <span>Automated Host Execution Disabled</span>
                      </div>
                      <p className="text-[11px] text-amber-200/90 leading-relaxed">
                        {testPreview.runtime_disabled_reason ||
                          "Isolated container runtime (Docker) is unavailable on this host. Direct host execution is strictly blocked to safeguard your machine."}
                      </p>
                      <div className="pt-1.5 border-t border-amber-500/20">
                        <div className="text-[10px] font-semibold text-amber-300 uppercase tracking-wider mb-1">
                          Manual Local Terminal Command:
                        </div>
                        <div className="p-2 rounded bg-black/60 font-mono text-[11px] text-amber-100 border border-amber-500/20 break-all select-all">
                          cd "{testPreview.working_dir}" && {testCommand}
                        </div>
                      </div>
                    </div>
                  ) : (
                    <div className="p-2.5 rounded bg-emerald-500/10 border border-emerald-500/30 text-xs text-emerald-300 flex items-center gap-2">
                      <ShieldCheck className="w-4 h-4 text-emerald-400 shrink-0" />
                      <span>Isolated container sandbox active (offline, read-only repo).</span>
                    </div>
                  )}

                  <div className="p-2.5 rounded bg-surface-sunken border border-border-subtle text-xs space-y-1">
                    <div className="text-content-muted">Discovered Test Runners:</div>
                    <div className="flex flex-wrap gap-1">
                      {testPreview.discovered_tests?.map((t, idx) => (
                        <span key={idx} className="font-mono bg-accent/10 text-accent px-1.5 py-0.5 rounded text-[11px] border border-accent/20">
                          {t}
                        </span>
                      ))}
                    </div>
                  </div>

                  <div>
                    <label className="text-xs text-content-muted block mb-1">Execution Command</label>
                    <input
                      type="text"
                      value={testCommand}
                      onChange={(e) => setTestCommand(e.target.value)}
                      className="w-full p-2 bg-surface-sunken border border-border-subtle rounded font-mono text-xs text-content-main focus:outline-none focus:border-accent"
                    />
                  </div>

                  {testPreview.sandbox_available ? (
                    <>
                      {/* Safety Confirmation Checkbox */}
                      <label className="flex items-start gap-2 p-2.5 rounded bg-amber-500/10 border border-amber-500/20 text-xs text-amber-300 cursor-pointer">
                        <input
                          type="checkbox"
                          checked={userConfirmedTest}
                          onChange={(e) => setUserConfirmedTest(e.target.checked)}
                          className="mt-0.5 rounded accent-accent"
                        />
                        <span>I authorize executing this command in the isolated container sandbox.</span>
                      </label>

                      <button
                        onClick={executeTests}
                        disabled={isRunningTests || !userConfirmedTest}
                        className="w-full flex items-center justify-center gap-1.5 py-2 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 rounded transition-colors shadow-sm"
                      >
                        {isRunningTests ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Play className="w-3.5 h-3.5" />}
                        Execute Tests
                      </button>
                    </>
                  ) : (
                    <div className="p-2.5 rounded bg-surface-sunken border border-border-subtle text-center text-xs text-content-muted">
                      <span>Server-side execution is safely disabled on this host. Run the command above in your terminal.</span>
                    </div>
                  )}

                  {/* Terminal Output */}
                  {testResult && (
                    <div className="mt-3 p-2.5 bg-black rounded border border-border-subtle font-mono text-xs space-y-1.5">
                      <div className="flex items-center justify-between text-[11px]">
                        <span className={
                          testResult.status === "PASSED"
                            ? "text-emerald-400 font-bold"
                            : testResult.status === "EXECUTION_DISABLED"
                            ? "text-amber-400 font-bold"
                            : "text-rose-400 font-bold"
                        }>
                          STATUS: {testResult.status}
                        </span>
                        <span className="text-zinc-500">{testResult.duration_ms}ms</span>
                      </div>
                      <pre className="text-[11px] text-zinc-300 overflow-x-auto max-h-48 whitespace-pre-wrap">
                        {testResult.output || testResult.error_output || "No console output."}
                      </pre>
                    </div>
                  )}
                </div>
              ) : (
                <div className="py-6 text-center text-xs text-content-muted">
                  <LoadingSpinner size="sm" />
                  <p className="mt-2">Scanning repository test suites...</p>
                </div>
              )}
            </div>
          )}
        </div>

        {/* Center Column: Monaco Code Editor or Diff Viewer */}
        <div className="flex-1 flex flex-col bg-canvas border-r border-border-subtle overflow-hidden">
          {/* View Mode Header */}
          <div className="flex items-center justify-between px-4 py-2 bg-surface-raised border-b border-border-subtle shrink-0">
            <div className="flex items-center gap-2">
              <FileCode2 className="w-4 h-4 text-accent" />
              <span className="text-xs font-mono font-medium text-content-main">
                {activeFilePath || "No file selected"}
              </span>
              {selectedLine > 0 && (
                <span className="text-xs font-mono text-content-muted">Line {selectedLine}</span>
              )}
            </div>

            {/* Toggle between Source and Diff */}
            <div className="flex items-center gap-1.5 bg-surface-sunken p-0.5 rounded border border-border-subtle">
              <button
                onClick={() => setActiveView("source")}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors ${
                  activeView === "source"
                    ? "bg-surface-raised text-content-main shadow"
                    : "text-content-muted hover:text-content-main"
                }`}
              >
                Source View
              </button>
              <button
                onClick={() => setActiveView("diff")}
                disabled={!activePatch}
                className={`px-3 py-1 rounded text-xs font-medium transition-colors disabled:opacity-40 ${
                  activeView === "diff"
                    ? "bg-surface-raised text-content-main shadow"
                    : "text-content-muted hover:text-content-main"
                }`}
              >
                Diff Review
              </button>
            </div>
          </div>

          {/* Center Editor Container */}
          <div className="flex-1 relative overflow-hidden">
            {activeView === "diff" && activePatch ? (
              <DiffViewer
                originalContent={activePatch.original_content}
                proposedContent={activePatch.proposed_content}
                language={getMonacoLang(activePatch.file_path)}
                filePath={activePatch.file_path}
                startLine={activePatch.start_line}
                endLine={activePatch.end_line}
                patchId={activePatch.id}
                approvalStatus={activePatch.approval_status}
                explanation={activePatch.explanation}
                sideEffects={activePatch.side_effects}
                suggestedTests={activePatch.suggested_tests}
                onApprove={approveAndApplyFix}
                onReject={rejectFix}
                onRollback={rollbackFix}
                isApplying={isApplyingFix}
                isRollingBack={isRollingBack}
              />
            ) : fileContentError ? (
              <div className="flex flex-col items-center justify-center h-full p-8 text-center bg-canvas">
                <div className="w-10 h-10 rounded-full bg-rose-500/10 text-rose-400 flex items-center justify-center mb-3">
                  <FileCode2 className="w-5 h-5 text-rose-400" />
                </div>
                <p className="text-sm font-medium text-content-main mb-1">Failed to Load Source File</p>
                <p className="text-xs text-rose-400 max-w-md font-mono">{fileContentError}</p>
                <p className="text-xs text-content-muted mt-2">
                  Target file: <code className="text-content-main">{activeFilePath}</code>
                </p>
              </div>
            ) : isLoadingFile ? (
              <div className="flex flex-col items-center justify-center h-full bg-canvas">
                <LoadingSpinner size="md" />
                <span className="text-xs font-mono text-content-muted mt-3">Loading source code...</span>
              </div>
            ) : (
              <Editor
                height="100%"
                language={getMonacoLang(activeFilePath)}
                value={sourceCode}
                theme="vs-dark"
                onMount={(editor) => {
                  editorRef.current = editor;
                  if (selectedLine > 1) {
                    editor.revealLineInCenter(selectedLine);
                  }
                }}
                options={{
                  readOnly: true,
                  fontSize: 13,
                  lineNumbers: "on",
                  minimap: { enabled: true },
                  scrollBeyondLastLine: false,
                  wordWrap: "on",
                  automaticLayout: true,
                }}
              />
            )}
          </div>
        </div>

        {/* Right Column: Grounded AI Debug Assistant */}
        <div className="w-80 md:w-96 flex flex-col bg-surface-raised shrink-0 overflow-y-auto">
          {/* Header */}
          <div className="flex items-center justify-between p-3.5 border-b border-border-subtle bg-surface-sunken">
            <div className="flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-accent" />
              <span className="text-xs font-semibold text-content-main">Grounded AI Assistant</span>
            </div>
            <span className="text-[10px] px-2 py-0.5 rounded bg-accent/10 text-accent border border-accent/20 font-mono">
              gemini-3.5-flash-lite
            </span>
          </div>

          <div className="p-4 space-y-4">
            {/* Active Issue Context Card */}
            {selectedIssue ? (
              <div className="p-3 rounded-lg bg-surface-sunken border border-border-subtle space-y-1.5">
                <div className="flex items-center justify-between">
                  <span className={`px-2 py-0.5 rounded text-[10px] font-semibold border ${getSeverityBadge(selectedIssue.severity)}`}>
                    {selectedIssue.severity}
                  </span>
                  <span className="text-[11px] font-mono text-content-muted">
                    {selectedIssue.file_path}:{selectedIssue.start_line}
                  </span>
                </div>
                <h4 className="text-xs font-bold text-content-main">{selectedIssue.title}</h4>
                <p className="text-[11px] text-content-muted leading-relaxed">
                  {selectedIssue.description || "Static code defect requiring review."}
                </p>
              </div>
            ) : (
              <div className="p-4 text-center text-xs text-content-muted bg-surface-sunken rounded border border-border-subtle">
                Select an issue or analyze a stack trace to begin investigation.
              </div>
            )}

            {/* AI Explanation Card */}
            {isExplaining ? (
              <div className="py-6 text-center text-xs text-content-muted">
                <LoadingSpinner size="sm" />
                <p className="mt-2">Generating grounded root cause analysis...</p>
              </div>
            ) : aiExplanation ? (
              <div className="space-y-3">
                <div className="p-3 bg-surface-sunken rounded-lg border border-border-subtle space-y-2">
                  <div className="text-xs font-bold text-accent flex items-center gap-1.5">
                    <Sparkles className="w-3.5 h-3.5" />
                    Root Cause Diagnosis
                  </div>
                  <div className="text-xs text-content-subtle prose prose-invert prose-xs max-w-none leading-relaxed">
                    <ReactMarkdown>{aiExplanation.explanation}</ReactMarkdown>
                  </div>

                  {/* Citations */}
                  {aiExplanation.citations && aiExplanation.citations.length > 0 && (
                    <div className="mt-2 pt-2 border-t border-border-subtle space-y-1">
                      <div className="text-[11px] font-semibold text-content-muted">Citations:</div>
                      {aiExplanation.citations.map((c, idx) => (
                        <div
                          key={idx}
                          onClick={() => loadFileContent(c.file_path, c.start_line)}
                          className="flex items-center justify-between p-1 rounded bg-surface-raised hover:bg-accent/10 border border-border-subtle cursor-pointer text-[10px] font-mono text-content-main transition-colors"
                        >
                          <span className="truncate">{c.file_path}</span>
                          <span className="text-accent">Lines {c.start_line}-{c.end_line}</span>
                        </div>
                      ))}
                    </div>
                  )}
                </div>

                {/* Generate Fix Button */}
                <button
                  onClick={generateFix}
                  disabled={isGeneratingFix}
                  className="w-full flex items-center justify-center gap-1.5 py-2 text-xs font-semibold text-white bg-accent hover:bg-accent/90 disabled:opacity-50 rounded transition-colors shadow-sm"
                >
                  {isGeneratingFix ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                  Generate Surgical Fix Patch
                </button>
              </div>
            ) : null}

            {/* Patch Action Summary if Active */}
            {activePatch && (
              <div className="p-3 rounded-lg bg-surface-sunken border border-border-subtle space-y-2">
                <div className="flex items-center justify-between text-xs font-bold">
                  <span className="text-emerald-400">Proposed Patch Ready</span>
                  <span className="text-[10px] font-mono text-content-muted">Lines {activePatch.start_line}-{activePatch.end_line}</span>
                </div>
                <p className="text-[11px] text-content-muted">{activePatch.explanation}</p>
                <div className="pt-2 flex gap-2">
                  <button
                    onClick={() => setActiveView("diff")}
                    className="flex-1 py-1.5 text-xs font-medium text-center bg-surface-raised hover:bg-surface-sunken border border-border-subtle rounded text-content-main transition-colors"
                  >
                    Inspect Diff
                  </button>
                  {activePatch.approval_status === "PENDING" && (
                    <button
                      onClick={() => approveAndApplyFix(activePatch.id)}
                      disabled={isApplyingFix}
                      className="flex-1 py-1.5 text-xs font-semibold text-white bg-emerald-600 hover:bg-emerald-500 rounded transition-colors"
                    >
                      Apply
                    </button>
                  )}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
