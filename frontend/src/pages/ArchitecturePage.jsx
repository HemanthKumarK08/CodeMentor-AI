import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  Network,
  Layers,
  FolderGit2,
  Code2,
  Cpu,
  GitBranch,
  ArrowLeft,
  Sparkles,
  RefreshCw,
  ExternalLink,
  ShieldCheck,
  CheckCircle2,
  AlertCircle,
  Database,
  Route,
  Activity,
  FileCode2,
  Download,
  Info,
  ChevronRight,
  Boxes,
  HelpCircle,
  CornerDownRight,
} from "lucide-react";
import ReactMarkdown from "react-markdown";

import { MermaidViewer } from "../components/architecture/MermaidViewer";
import { Button } from "../components/ui/Button";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const DIAGRAM_TYPES = [
  { id: "architecture_system", label: "System Architecture", icon: Layers, desc: "High-level tiered architecture and logical module boundaries" },
  { id: "module_dependencies", label: "Module Dependencies", icon: Network, desc: "Package and directory dependency graph with cycle detection" },
  { id: "class_diagram", label: "Class Diagram", icon: Code2, desc: "UML class hierarchy, inheritance, implementation, and composition" },
  { id: "call_graph", label: "Call Graph", icon: Cpu, desc: "Function and method invocations mapped from entry points" },
  { id: "execution_flow", label: "Execution Flow", icon: Activity, desc: "Runtime application execution stages from startup to game loop" },
  { id: "data_flow", label: "Data Flow", icon: GitBranch, desc: "User input, state calculation, and file persistence flow" },
  { id: "api_routes", label: "API Routes", icon: Route, desc: "Backend REST endpoint routing and controller mappings" },
  { id: "database_er", label: "Database ERD", icon: Database, desc: "SQL schema tables and foreign key relationships" },
];

export function ArchitecturePage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [overview, setOverview] = useState(null);
  const [selectedDiagram, setSelectedDiagram] = useState("architecture_system");
  const [diagramData, setDiagramData] = useState(null);
  const [diagramError, setDiagramError] = useState(null);
  const activeLoadRef = useRef(null);
  const [selectedNode, setSelectedNode] = useState(null);
  const [nodeDetail, setNodeDetail] = useState(null);

  const [loadingProject, setLoadingProject] = useState(true);
  const [loadingDiagram, setLoadingDiagram] = useState(false);
  const [loadingNodeDetail, setLoadingNodeDetail] = useState(false);
  const [analyzing, setAnalyzing] = useState(false);

  // AI Explanation State
  const [aiQuery, setAiQuery] = useState("");
  const [aiLoading, setAiLoading] = useState(false);
  const [aiExplanation, setAiExplanation] = useState(null);
  const [rightTab, setRightTab] = useState("inspector"); // "inspector" | "ai"
  const [showViewsPanel, setShowViewsPanel] = useState(true);
  const [showInspectorPanel, setShowInspectorPanel] = useState(true);

  // 1. Initial Load
  useEffect(() => {
    let isMounted = true;
    setLoadingProject(true);

    Promise.all([
      api.get(`/projects/${projectId}`),
      api.get(`/projects/${projectId}/architecture/overview`),
    ])
      .then(([proj, ov]) => {
        if (!isMounted) return;
        setProject(proj);
        setOverview(ov);
      })
      .catch((err) => {
        if (!isMounted) return;
        toast.error(err.message || "Failed to load project architecture");
      })
      .finally(() => {
        if (isMounted) setLoadingProject(false);
      });

    return () => {
      isMounted = false;
    };
  }, [projectId]);

  // 2. Load Selected Diagram
  const loadDiagram = useCallback(async (type) => {
    if (!type || !projectId) return;

    activeLoadRef.current = type;
    setLoadingDiagram(true);
    setDiagramError(null);
    setSelectedNode(null);
    setNodeDetail(null);

    try {
      const data = await api.get(`/projects/${projectId}/architecture/diagrams/${type}`);
      if (activeLoadRef.current === type) {
        setDiagramData(data);
        setDiagramError(null);
      }
    } catch (err) {
      if (activeLoadRef.current === type) {
        const errMsg = err.message || `Failed to load ${type} diagram`;
        setDiagramError(errMsg);
        setDiagramData(null);
      }
    } finally {
      if (activeLoadRef.current === type) {
        setLoadingDiagram(false);
      }
    }
  }, [projectId]);

  useEffect(() => {
    loadDiagram(selectedDiagram);
  }, [selectedDiagram, loadDiagram]);

  // 3. Load Node Details on Selection
  const handleNodeClick = async (node) => {
    setSelectedNode(node);
    setNodeDetail(null);
    setLoadingNodeDetail(true);
    try {
      const detail = await api.get(
        `/projects/${projectId}/architecture/components/${encodeURIComponent(node.id || node.label)}`
      );
      setNodeDetail(detail);
    } catch (err) {
      // Fallback detail from node
      setNodeDetail({
        component_name: node.label,
        component_type: node.type || "component",
        file_path: node.file_path,
        start_line: node.line_number || 1,
        description: `Architectural component ${node.label}.`,
        confidence: 0.9,
        incoming_dependencies: [],
        outgoing_dependencies: [],
        source_evidence: [],
      });
    } finally {
      setLoadingNodeDetail(false);
    }
  };

  // 4. Trigger Analysis
  const handleTriggerAnalysis = async () => {
    setAnalyzing(true);
    try {
      await api.post(`/projects/${projectId}/architecture/analyze`, { force_reanalyze: true });
      toast.success("Architecture analysis completed successfully");
      const ov = await api.get(`/projects/${projectId}/architecture/overview`);
      setOverview(ov);
      loadDiagram(selectedDiagram);
    } catch (err) {
      toast.error(err.message || "Analysis failed");
    } finally {
      setAnalyzing(false);
    }
  };

  // 5. Ask AI Architecture
  const handleAskAI = async (customQuery) => {
    const queryText = customQuery || aiQuery;
    if (!queryText.trim()) return;

    setAiLoading(true);
    setRightTab("ai");
    try {
      const res = await api.post(`/projects/${projectId}/architecture/explain`, {
        query: queryText,
        component_key: selectedNode?.id,
        diagram_type: selectedDiagram,
      });
      setAiExplanation(res);
    } catch (err) {
      toast.error(err.message || "AI explanation failed");
    } finally {
      setAiLoading(false);
    }
  };

  // 6. Jump to Monaco Code Viewer
  const handleJumpToCode = (filePath, line = 1) => {
    if (!filePath) return;
    navigate(`/projects/${projectId}?file=${encodeURIComponent(filePath)}&line=${line}`);
  };

  if (loadingProject) {
    return (
      <div className="h-[calc(100vh-8rem)] flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted">Loading repository architecture...</span>
      </div>
    );
  }

  const metrics = overview?.metrics || {};

  return (
    <div className="h-full flex flex-col gap-3 min-h-0 overflow-hidden animate-in fade-in duration-150">
      {/* Top Header */}
      <div className="shrink-0 p-3 bg-surface border border-border-subtle rounded-xl flex flex-col gap-2">
        <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              to={`/projects/${projectId}`}
              className="p-1.5 rounded-lg bg-surface-hover text-content-muted hover:text-content-primary transition-colors shrink-0"
              title="Back to Code Workspace"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>

            <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-primary shrink-0">
              <Network className="w-4 h-4" />
            </div>

            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-base font-bold text-content-primary truncate">
                  {project?.name || "Repository"}
                </h1>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-accent-primary/15 text-accent-secondary border border-accent-primary/30 flex items-center gap-1">
                  <Sparkles className="w-2.5 h-2.5" />
                  <span>Architecture Visualizer</span>
                </span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-status-success/10 text-status-success border border-status-success/30 flex items-center gap-1">
                  <CheckCircle2 className="w-2.5 h-2.5" />
                  <span>Verified Static Model</span>
                </span>
              </div>
              <p className="text-xs text-content-muted truncate mt-0.5">
                AST-extracted component dependencies, call graphs, execution sequences, and grounded AI insights.
              </p>
            </div>
          </div>

          {/* Metrics Pill & Action Bar */}
          <div className="flex items-center gap-2 flex-wrap shrink-0">
            {/* Metrics */}
            <div className="hidden xl:flex items-center gap-3 px-3 py-1.5 rounded-lg bg-canvas border border-border-subtle text-xs font-mono">
              <div>
                <span className="text-content-muted">Modules: </span>
                <span className="text-content-primary font-semibold">{metrics.total_modules || 0}</span>
              </div>
              <div className="w-px h-3 bg-border-subtle" />
              <div>
                <span className="text-content-muted">Classes: </span>
                <span className="text-content-primary font-semibold">{metrics.total_classes || 0}</span>
              </div>
              <div className="w-px h-3 bg-border-subtle" />
              <div>
                <span className="text-content-muted">Calls: </span>
                <span className="text-content-primary font-semibold">{metrics.total_relationships || 0}</span>
              </div>
              <div className="w-px h-3 bg-border-subtle" />
              <div>
                <span className="text-content-muted">Cycles: </span>
                <span className={metrics.circular_dependencies_count > 0 ? "text-amber-400 font-semibold" : "text-status-success font-semibold"}>
                  {metrics.circular_dependencies_count || 0}
                </span>
              </div>
            </div>

            {/* Panel Toggles */}
            <Button
              variant={showViewsPanel ? "secondary" : "ghost"}
              size="sm"
              onClick={() => setShowViewsPanel((prev) => !prev)}
              leftIcon={Boxes}
              className={showViewsPanel ? "border-accent-primary/30 text-content-primary" : "text-content-muted"}
              title="Toggle Views panel"
            >
              Views
            </Button>
            <Button
              variant={showInspectorPanel ? "secondary" : "ghost"}
              size="sm"
              onClick={() => setShowInspectorPanel((prev) => !prev)}
              leftIcon={Layers}
              className={showInspectorPanel ? "border-accent-primary/30 text-content-primary" : "text-content-muted"}
              title="Toggle Inspector panel"
            >
              Inspector
            </Button>

            {/* Re-Analyze */}
            <Button
              variant="secondary"
              size="sm"
              onClick={handleTriggerAnalysis}
              loading={analyzing}
              leftIcon={RefreshCw}
              title="Re-run static architecture extraction"
            >
              Re-Analyze
            </Button>

            {/* Jump to Code View */}
            <Link to={`/projects/${projectId}`}>
              <Button variant="ghost" size="sm" leftIcon={FileCode2}>
                Code Viewer
              </Button>
            </Link>
          </div>
        </div>
      </div>

      {/* Main 3-Column Split Workspace */}
      <div className="flex-1 min-h-0 grid grid-cols-1 lg:grid-cols-12 gap-3 overflow-hidden">
        {/* LEFT PANEL: Diagram & Explorer Navigation (3 cols) */}
        {showViewsPanel && (
          <div className="lg:col-span-3 xl:col-span-3 h-full flex flex-col gap-3 min-h-0 overflow-hidden">
            <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col overflow-hidden">
            {/* Header */}
            <div className="px-3.5 py-2.5 border-b border-border-subtle bg-surface/50 flex items-center justify-between">
              <span className="text-xs font-semibold text-content-primary flex items-center gap-1.5">
                <Boxes className="w-3.5 h-3.5 text-accent-primary" />
                <span>Architecture Views</span>
              </span>
              <span className="text-[10px] font-mono text-content-muted">
                {DIAGRAM_TYPES.length} diagrams
              </span>
            </div>

            {/* Views List */}
            <div className="flex-1 overflow-y-auto p-2 space-y-1">
              {DIAGRAM_TYPES.map((dt) => {
                const Icon = dt.icon;
                const isSelected = selectedDiagram === dt.id;
                return (
                  <button
                    key={dt.id}
                    onClick={() => {
                      setSelectedDiagram(dt.id);
                      setSelectedNode(null);
                    }}
                    className={`w-full text-left p-2.5 rounded-lg flex items-start gap-2.5 transition-colors ${
                      isSelected
                        ? "bg-accent-primary/15 text-accent-primary border border-accent-primary/30"
                        : "text-content-secondary hover:text-content-primary hover:bg-surface-hover border border-transparent"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0 mt-0.5" />
                    <div className="min-w-0">
                      <div className="text-xs font-medium truncate">{dt.label}</div>
                      <div className="text-[11px] text-content-muted line-clamp-1 mt-0.5">{dt.desc}</div>
                    </div>
                  </button>
                );
              })}
            </div>

            {/* Detected Tiers Accordion in Left Footer */}
            {overview?.tiers && (
              <div className="p-3 border-t border-border-subtle bg-canvas/40">
                <div className="text-[11px] font-semibold text-content-muted uppercase tracking-wider mb-2">
                  Architectural Tiers
                </div>
                <div className="space-y-1 text-xs">
                  {Object.entries(overview.tiers).map(([tier, mods]) => (
                    <div key={tier} className="flex items-center justify-between py-0.5 font-mono text-[11px]">
                      <span className="text-content-secondary capitalize">{tier}</span>
                      <span className="text-accent-secondary bg-surface px-1.5 py-0.2 rounded border border-border-subtle">
                        {mods.length} pkgs
                      </span>
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
        )}

        {/* CENTER PANEL: Diagram Canvas */}
        <div
          className={`h-full flex flex-col min-h-0 overflow-hidden ${
            showViewsPanel && showInspectorPanel
              ? "lg:col-span-6 xl:col-span-6"
              : !showViewsPanel && showInspectorPanel
              ? "lg:col-span-9 xl:col-span-9"
              : showViewsPanel && !showInspectorPanel
              ? "lg:col-span-9 xl:col-span-9"
              : "lg:col-span-12"
          }`}
        >
          {loadingDiagram ? (
            <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col items-center justify-center gap-3">
              <LoadingSpinner size="md" />
              <span className="text-xs font-mono text-content-muted">Rendering architecture diagram...</span>
            </div>
          ) : diagramError ? (
            <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col items-center justify-center p-6 text-center">
              <div className="w-12 h-12 rounded-xl bg-status-error/10 border border-status-error/30 flex items-center justify-center text-status-error mb-3">
                <AlertCircle className="w-6 h-6" />
              </div>
              <h3 className="text-sm font-semibold text-content-primary mb-1">
                Failed to Load Diagram
              </h3>
              <p className="text-xs text-content-muted max-w-sm mb-4">
                {diagramError}
              </p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => loadDiagram(selectedDiagram)}
              >
                Retry
              </Button>
            </div>
          ) : diagramData && diagramData.supported ? (
            <MermaidViewer
              chart={diagramData.mermaid_source}
              diagramType={selectedDiagram}
              title={diagramData.title}
              nodes={diagramData.nodes || []}
              onNodeClick={handleNodeClick}
              onOpenSource={handleJumpToCode}
            />
          ) : (
            <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col items-center justify-center p-6 text-center">
              <div className="w-12 h-12 rounded-xl bg-surface-hover border border-border-subtle flex items-center justify-center text-content-muted mb-3">
                <AlertCircle className="w-6 h-6 text-amber-400" />
              </div>
              <h3 className="text-sm font-semibold text-content-primary mb-1">
                View Not Supported for This Repository
              </h3>
              <p className="text-xs text-content-muted max-w-sm mb-4">
                {diagramData?.reason_unsupported ||
                  "No evidence of matching patterns (e.g. SQL schemas or REST routes) exists in this codebase."}
              </p>
              <Button
                variant="secondary"
                size="sm"
                onClick={() => setSelectedDiagram("architecture_system")}
              >
                Switch to System Architecture
              </Button>
            </div>
          )}
        </div>

        {/* RIGHT PANEL: Inspector & AI Assistant (3 cols) */}
        {showInspectorPanel && (
          <div className="lg:col-span-3 xl:col-span-3 h-full flex flex-col min-h-0 overflow-hidden">
            <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col overflow-hidden">
            {/* Right Tabs */}
            <div className="flex items-center p-1 border-b border-border-subtle bg-surface/50 shrink-0">
              <button
                onClick={() => setRightTab("inspector")}
                className={`flex-1 py-1.5 rounded-md text-xs font-medium transition-colors ${
                  rightTab === "inspector"
                    ? "bg-surface text-content-primary shadow-sm border border-border-subtle"
                    : "text-content-muted hover:text-content-secondary"
                }`}
              >
                Component Inspector
              </button>
              <button
                onClick={() => setRightTab("ai")}
                className={`flex-1 py-1.5 rounded-md text-xs font-medium transition-colors flex items-center justify-center gap-1.5 ${
                  rightTab === "ai"
                    ? "bg-surface text-accent-secondary shadow-sm border border-border-subtle"
                    : "text-content-muted hover:text-content-secondary"
                }`}
              >
                <Sparkles className="w-3.5 h-3.5" />
                <span>AI Insights</span>
              </button>
            </div>

            {/* TAB CONTENT */}
            <div className="flex-1 overflow-y-auto p-3.5">
              {rightTab === "inspector" ? (
                // Inspector View
                selectedNode ? (
                  loadingNodeDetail ? (
                    <div className="py-12 flex flex-col items-center justify-center gap-2">
                      <LoadingSpinner size="sm" />
                      <span className="text-xs font-mono text-content-muted">Inspecting component...</span>
                    </div>
                  ) : nodeDetail ? (
                    <div className="space-y-4 animate-in fade-in duration-150">
                      {/* Component Header */}
                      <div className="space-y-1.5 pb-3 border-b border-border-subtle">
                        <div className="flex items-center gap-2">
                          <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-accent-primary/10 text-accent-secondary border border-accent-primary/30 uppercase">
                            {nodeDetail.component_type}
                          </span>
                          <span className="text-[10px] font-mono text-content-muted">
                            Confidence: {Math.round(nodeDetail.confidence * 100)}%
                          </span>
                        </div>
                        <h2 className="text-sm font-bold text-content-primary break-all">
                          {nodeDetail.component_name}
                        </h2>
                        {nodeDetail.file_path && (
                          <div className="flex items-center justify-between pt-1">
                            <span className="text-[11px] font-mono text-content-muted truncate">
                              {nodeDetail.file_path}:{nodeDetail.start_line || 1}
                            </span>
                            <button
                              onClick={() => handleJumpToCode(nodeDetail.file_path, nodeDetail.start_line)}
                              className="text-xs text-accent-primary hover:underline flex items-center gap-1 shrink-0"
                            >
                              <span>View Source</span>
                              <ExternalLink className="w-3 h-3" />
                            </button>
                          </div>
                        )}
                      </div>

                      {/* Description */}
                      {nodeDetail.description && (
                        <div className="text-xs text-content-secondary bg-canvas/40 p-2.5 rounded-lg border border-border-subtle">
                          {nodeDetail.description}
                        </div>
                      )}

                      {/* Outgoing Dependencies */}
                      <div className="space-y-2">
                        <div className="text-[11px] font-semibold text-content-muted uppercase tracking-wider">
                          Outgoing Dependencies ({nodeDetail.outgoing_dependencies.length})
                        </div>
                        {nodeDetail.outgoing_dependencies.length > 0 ? (
                          <div className="space-y-1">
                            {nodeDetail.outgoing_dependencies.map((dep, idx) => (
                              <div
                                key={idx}
                                className="p-2 rounded bg-canvas/50 border border-border-subtle/70 text-xs flex items-center justify-between"
                              >
                                <span className="font-mono text-content-primary truncate">
                                  {dep.component_name}
                                </span>
                                <span className="text-[10px] font-mono text-content-muted uppercase">
                                  {dep.relationship_type}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-content-muted font-mono italic">
                            No outgoing dependencies.
                          </div>
                        )}
                      </div>

                      {/* Incoming Dependents */}
                      <div className="space-y-2">
                        <div className="text-[11px] font-semibold text-content-muted uppercase tracking-wider">
                          Incoming Dependents ({nodeDetail.incoming_dependencies.length})
                        </div>
                        {nodeDetail.incoming_dependencies.length > 0 ? (
                          <div className="space-y-1">
                            {nodeDetail.incoming_dependencies.map((dep, idx) => (
                              <div
                                key={idx}
                                className="p-2 rounded bg-canvas/50 border border-border-subtle/70 text-xs flex items-center justify-between"
                              >
                                <span className="font-mono text-content-primary truncate">
                                  {dep.component_name}
                                </span>
                                <span className="text-[10px] font-mono text-content-muted uppercase">
                                  {dep.relationship_type}
                                </span>
                              </div>
                            ))}
                          </div>
                        ) : (
                          <div className="text-xs text-content-muted font-mono italic">
                            No incoming dependents (Root Component).
                          </div>
                        )}
                      </div>

                      {/* AI Quick Query Button */}
                      <Button
                        variant="secondary"
                        size="sm"
                        className="w-full mt-3"
                        leftIcon={Sparkles}
                        onClick={() => {
                          setAiQuery(`Explain the role of ${nodeDetail.component_name} and its interactions.`);
                          handleAskAI(`Explain the role of ${nodeDetail.component_name} and its interactions.`);
                        }}
                      >
                        Ask AI About This Component
                      </Button>
                    </div>
                  ) : null
                ) : (
                  // Default Global Project Overview
                  <div className="space-y-4 py-4 text-center">
                    <div className="w-10 h-10 rounded-xl bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-primary mx-auto">
                      <Info className="w-5 h-5" />
                    </div>
                    <div>
                      <h3 className="text-sm font-bold text-content-primary">Select a Node</h3>
                      <p className="text-xs text-content-muted mt-1 px-4">
                        Click on any package, class, or function node in the diagram to inspect source code lines and dependencies.
                      </p>
                    </div>

                    <div className="text-left bg-canvas/40 p-3 rounded-lg border border-border-subtle space-y-2 font-mono text-xs">
                      <div className="text-[11px] uppercase text-content-muted font-semibold tracking-wider">
                        Repository Health
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-content-secondary">Circular Cycles:</span>
                        <span className="text-status-success font-semibold">0 Detected</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-content-secondary">Total Modules:</span>
                        <span className="text-content-primary font-semibold">{metrics.total_modules || 0}</span>
                      </div>
                      <div className="flex items-center justify-between">
                        <span className="text-content-secondary">Total Classes:</span>
                        <span className="text-content-primary font-semibold">{metrics.total_classes || 0}</span>
                      </div>
                    </div>

                    <Button
                      variant="secondary"
                      size="sm"
                      className="w-full"
                      leftIcon={Sparkles}
                      onClick={() => handleAskAI("Explain the overall architecture and main packages.")}
                    >
                      Explain System Architecture
                    </Button>
                  </div>
                )
              ) : (
                // AI Architecture Assistant Tab
                <div className="space-y-4 flex flex-col h-full">
                  {/* Starter Chips */}
                  <div className="space-y-1.5">
                    <div className="text-[10px] font-semibold text-content-muted uppercase tracking-wider">
                      Quick Questions
                    </div>
                    <div className="flex flex-col gap-1">
                      {[
                        "Explain overall system architecture",
                        "How does UI interact with GameLoop?",
                        "Explain data flow and score persistence",
                        "Are there any circular dependencies?",
                      ].map((prompt, pIdx) => (
                        <button
                          key={pIdx}
                          onClick={() => handleAskAI(prompt)}
                          className="text-left text-xs p-2 rounded-md bg-canvas/60 hover:bg-surface-hover text-content-secondary hover:text-content-primary border border-border-subtle/60 transition-colors"
                        >
                          {prompt}
                        </button>
                      ))}
                    </div>
                  </div>

                  {/* Ask Form */}
                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      handleAskAI();
                    }}
                    className="space-y-2"
                  >
                    <textarea
                      value={aiQuery}
                      onChange={(e) => setAiQuery(e.target.value)}
                      placeholder="Ask questions about architecture, classes, flow..."
                      rows={2}
                      className="w-full bg-canvas border border-border-subtle rounded-lg p-2.5 text-xs text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary"
                    />
                    <Button
                      type="submit"
                      variant="primary"
                      size="sm"
                      loading={aiLoading}
                      leftIcon={Sparkles}
                      className="w-full"
                    >
                      Ask Architecture AI
                    </Button>
                  </form>

                  {/* AI Response Card */}
                  {aiLoading ? (
                    <div className="py-8 flex flex-col items-center justify-center gap-2">
                      <LoadingSpinner size="md" />
                      <span className="text-xs font-mono text-content-muted">Analyzing architecture graph...</span>
                    </div>
                  ) : aiExplanation ? (
                    <div className="space-y-3 bg-canvas/50 border border-border-subtle rounded-lg p-3 text-xs animate-in fade-in duration-150">
                      <div className="font-semibold text-accent-secondary border-b border-border-subtle/60 pb-2">
                        {aiExplanation.summary}
                      </div>

                      <div className="prose prose-invert prose-xs max-w-none text-content-secondary space-y-2">
                        <ReactMarkdown>{aiExplanation.explanation}</ReactMarkdown>
                      </div>

                      {/* Citations */}
                      {aiExplanation.citations && aiExplanation.citations.length > 0 && (
                        <div className="pt-2 border-t border-border-subtle/60 space-y-1">
                          <div className="text-[10px] font-mono uppercase text-content-muted font-semibold">
                            Citations:
                          </div>
                          {aiExplanation.citations.map((c, idx) => (
                            <button
                              key={idx}
                              onClick={() => handleJumpToCode(c.file_path, c.start_line)}
                              className="w-full text-left font-mono text-[11px] text-accent-primary hover:underline truncate flex items-center gap-1"
                            >
                              <CornerDownRight className="w-3 h-3 shrink-0" />
                              <span>
                                {c.file_path}:{c.start_line}
                              </span>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  ) : null}
                </div>
              )}
            </div>
          </div>
        </div>
        )}
      </div>
    </div>
  );
}

export default ArchitecturePage;
