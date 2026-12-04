import React, { useState, useEffect, useCallback, useRef } from "react";
import { useParams, useNavigate, Link } from "react-router-dom";
import {
  FolderGit2,
  GitBranch,
  ArrowLeft,
  FileCode2,
  Layers,
  Sparkles,
  RefreshCw,
  RotateCcw,
  ExternalLink,
  Shield,
  Clock,
  HardDrive,
  Trash2,
  Code2,
  CheckCircle2,
  AlertCircle,
  Database,
  Cpu,
  Network,
  Bug,
} from "lucide-react";
import { FileTree } from "../components/file-tree/FileTree";
import { SymbolExplorer } from "../components/symbols/SymbolExplorer";
import { CodeViewer } from "../components/editor/CodeViewer";
import { ChatPanel } from "../components/chat/ChatPanel";
import { Button } from "../components/ui/Button";
import { Modal } from "../components/ui/Modal";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

const DEFAULT_EXPLORER_WIDTH = 240;
const MIN_EXPLORER_WIDTH = 180;
const MAX_EXPLORER_WIDTH = 420;

const DEFAULT_CHAT_WIDTH = 360;
const MIN_CHAT_WIDTH = 300;
const MAX_CHAT_WIDTH = 650;

const MIN_EDITOR_WIDTH = 350;
const SPLITTER_WIDTH = 8;

const getLayoutStorageKey = (pId) => `codementor_layout_workspace_${pId || "default"}`;

function loadPersistedLayout(pId) {
  try {
    const raw = localStorage.getItem(getLayoutStorageKey(pId));
    if (raw) {
      const parsed = JSON.parse(raw);
      const explorerWidth =
        typeof parsed.explorerWidth === "number" &&
        parsed.explorerWidth >= MIN_EXPLORER_WIDTH &&
        parsed.explorerWidth <= MAX_EXPLORER_WIDTH
          ? parsed.explorerWidth
          : DEFAULT_EXPLORER_WIDTH;

      const chatWidth =
        typeof parsed.chatWidth === "number" &&
        parsed.chatWidth >= MIN_CHAT_WIDTH &&
        parsed.chatWidth <= MAX_CHAT_WIDTH
          ? parsed.chatWidth
          : DEFAULT_CHAT_WIDTH;

      const showFileTree = typeof parsed.showFileTree === "boolean" ? parsed.showFileTree : true;
      const showChat = typeof parsed.showChat === "boolean" ? parsed.showChat : true;

      return { explorerWidth, chatWidth, showFileTree, showChat };
    }
  } catch {}
  return {
    explorerWidth: DEFAULT_EXPLORER_WIDTH,
    chatWidth: DEFAULT_CHAT_WIDTH,
    showFileTree: true,
    showChat: true,
  };
}

export function ProjectWorkspace() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const toast = useToast();

  const [project, setProject] = useState(null);
  const [indexingStats, setIndexingStats] = useState(null);
  const [fileTree, setFileTree] = useState(null);
  const [selectedFile, setSelectedFile] = useState(null);
  const [fileContent, setFileContent] = useState(null);

  const [activeTab, setActiveTab] = useState("files"); // "files" | "symbols"
  const [targetRange, setTargetRange] = useState(null);
  const [selectedSymbolId, setSelectedSymbolId] = useState(null);

  // Resizable layout state with localStorage persistence
  const [layout, setLayout] = useState(() => loadPersistedLayout(projectId));
  const [isDragging, setIsDragging] = useState(null); // 'explorer' | 'chat' | null
  const workspaceRef = useRef(null);
  const dragStartXRef = useRef(0);
  const dragStartWidthRef = useRef(0);

  const explorerWidth = layout.explorerWidth;
  const chatWidth = layout.chatWidth;
  const showFileTree = layout.showFileTree;
  const showChat = layout.showChat;

  // Persist layout changes
  useEffect(() => {
    try {
      localStorage.setItem(getLayoutStorageKey(projectId), JSON.stringify(layout));
    } catch {}
  }, [layout, projectId]);

  const handleToggleFileTree = () => {
    setLayout((prev) => ({ ...prev, showFileTree: !prev.showFileTree }));
  };

  const handleToggleChat = () => {
    setLayout((prev) => ({ ...prev, showChat: !prev.showChat }));
  };

  const handleResetLayout = () => {
    const defaults = {
      explorerWidth: DEFAULT_EXPLORER_WIDTH,
      chatWidth: DEFAULT_CHAT_WIDTH,
      showFileTree: true,
      showChat: true,
    };
    setLayout(defaults);
    try {
      localStorage.removeItem(getLayoutStorageKey(projectId));
    } catch {}
    toast.info("Workspace layout reset to default arrangement");
  };

  // Pointer event handlers for Explorer Splitter
  const handleExplorerPointerDown = (e) => {
    e.preventDefault();
    dragStartXRef.current = e.clientX;
    dragStartWidthRef.current = layout.explorerWidth;
    setIsDragging("explorer");
  };

  // Pointer event handlers for Chat Splitter
  const handleChatPointerDown = (e) => {
    e.preventDefault();
    dragStartXRef.current = e.clientX;
    dragStartWidthRef.current = layout.chatWidth;
    setIsDragging("chat");
  };

  // Keyboard accessibility for splitters
  const handleExplorerKeyDown = (e) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setLayout((prev) => ({
        ...prev,
        explorerWidth: Math.max(MIN_EXPLORER_WIDTH, prev.explorerWidth - 10),
      }));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setLayout((prev) => ({
        ...prev,
        explorerWidth: Math.min(MAX_EXPLORER_WIDTH, prev.explorerWidth + 10),
      }));
    }
  };

  const handleChatKeyDown = (e) => {
    if (e.key === "ArrowLeft") {
      e.preventDefault();
      setLayout((prev) => ({
        ...prev,
        chatWidth: Math.min(MAX_CHAT_WIDTH, prev.chatWidth + 10),
      }));
    } else if (e.key === "ArrowRight") {
      e.preventDefault();
      setLayout((prev) => ({
        ...prev,
        chatWidth: Math.max(MIN_CHAT_WIDTH, prev.chatWidth - 10),
      }));
    }
  };

  // Global mouse / touch drag listeners
  useEffect(() => {
    if (!isDragging) return;

    const handlePointerMove = (e) => {
      if (!workspaceRef.current) return;
      const containerRect = workspaceRef.current.getBoundingClientRect();
      const totalWidth = containerRect.width;

      if (isDragging === "explorer") {
        const delta = e.clientX - dragStartXRef.current;
        let newWidth = dragStartWidthRef.current + delta;

        // Clamp to min/max
        newWidth = Math.max(MIN_EXPLORER_WIDTH, Math.min(MAX_EXPLORER_WIDTH, newWidth));

        // Enforce editor minimum usable width
        const activeChatWidth = layout.showChat ? layout.chatWidth : 0;
        const totalSplitters = (layout.showChat ? SPLITTER_WIDTH : 0) + SPLITTER_WIDTH;
        const maxAllowedForExplorer = totalWidth - activeChatWidth - totalSplitters - MIN_EDITOR_WIDTH;
        if (newWidth > maxAllowedForExplorer) {
          newWidth = Math.max(MIN_EXPLORER_WIDTH, maxAllowedForExplorer);
        }

        setLayout((prev) => ({ ...prev, explorerWidth: Math.round(newWidth) }));
      } else if (isDragging === "chat") {
        const delta = dragStartXRef.current - e.clientX;
        let newWidth = dragStartWidthRef.current + delta;

        // Clamp to min/max
        newWidth = Math.max(MIN_CHAT_WIDTH, Math.min(MAX_CHAT_WIDTH, newWidth));

        // Enforce editor minimum usable width
        const activeExplorerWidth = layout.showFileTree ? layout.explorerWidth : 0;
        const totalSplitters = (layout.showFileTree ? SPLITTER_WIDTH : 0) + SPLITTER_WIDTH;
        const maxAllowedForChat = totalWidth - activeExplorerWidth - totalSplitters - MIN_EDITOR_WIDTH;
        if (newWidth > maxAllowedForChat) {
          newWidth = Math.max(MIN_CHAT_WIDTH, maxAllowedForChat);
        }

        setLayout((prev) => ({ ...prev, chatWidth: Math.round(newWidth) }));
      }
    };

    const handlePointerUp = () => {
      setIsDragging(null);
    };

    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", handlePointerUp);
    };
  }, [isDragging, layout]);

  const [loadingProject, setLoadingProject] = useState(true);
  const [loadingTree, setLoadingTree] = useState(true);
  const [loadingContent, setLoadingContent] = useState(false);
  const [contentError, setContentError] = useState(null);

  // Indexing lifecycle state
  const [isIndexing, setIsIndexing] = useState(false);
  const [indexingJob, setIndexingJob] = useState(null);
  const [rebuildModalOpen, setRebuildModalOpen] = useState(false);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [isDeleting, setIsDeleting] = useState(false);

  const pollIntervalRef = useRef(null);

  // Load project details
  const loadProject = useCallback(async () => {
    try {
      const data = await api.get(`/projects/${projectId}`);
      setProject(data);
    } catch (err) {
      toast.error(err.message || "Failed to load project details");
      navigate("/dashboard");
    }
  }, [projectId, navigate, toast]);

  // Load indexing stats
  const loadStats = useCallback(async () => {
    try {
      const stats = await api.get(`/projects/${projectId}/index/stats`);
      setIndexingStats(stats);
    } catch (err) {
      // Ignore stats error if project not indexed yet
    }
  }, [projectId]);

  // Initial load
  useEffect(() => {
    let isMounted = true;
    setLoadingProject(true);

    Promise.all([
      api.get(`/projects/${projectId}`).catch((e) => null),
      api.get(`/projects/${projectId}/index/stats`).catch((e) => null),
    ]).then(([projData, statsData]) => {
      if (!isMounted) return;
      if (projData) setProject(projData);
      if (statsData) setIndexingStats(statsData);
      setLoadingProject(false);
    });

    return () => {
      isMounted = false;
    };
  }, [projectId]);

  // Fetch file tree
  useEffect(() => {
    let isMounted = true;

    async function loadTree() {
      setLoadingTree(true);
      try {
        const treeData = await api.get(`/projects/${projectId}/files/tree`);
        if (isMounted) {
          setFileTree(treeData);
          const children = Array.isArray(treeData) ? treeData : treeData?.children || [];
          const firstFile = findFirstFile(children);
          if (firstFile) {
            handleSelectFile(firstFile);
          }
        }
      } catch (err) {
        if (isMounted) {
          toast.error(err.message || "Failed to load project file tree");
        }
      } finally {
        if (isMounted) setLoadingTree(false);
      }
    }

    if (projectId) {
      loadTree();
    }

    return () => {
      isMounted = false;
    };
  }, [projectId]);

  // Helper to find the first file in the tree
  function findFirstFile(nodes) {
    if (!nodes || !nodes.length) return null;
    for (const node of nodes) {
      if (node.type === "file") return node;
      if (node.type === "directory" && node.children) {
        const found = findFirstFile(node.children);
        if (found) return found;
      }
    }
    return null;
  }

  // Handle file selection
  const handleSelectFile = async (node) => {
    if (!node || node.type !== "file") return;
    setSelectedFile(node);
    setLoadingContent(true);
    setContentError(null);
    setTargetRange(null);
    setSelectedSymbolId(null);

    try {
      const data = await api.get(
        `/projects/${projectId}/files/content?path=${encodeURIComponent(node.path)}`
      );
      setFileContent(data);
    } catch (err) {
      setContentError(err.message || "Failed to retrieve file content");
      setFileContent(null);
    } finally {
      setLoadingContent(false);
    }
  };

  useEffect(() => {
    if (import.meta.env.DEV) {
      window.__selectFileForTest = handleSelectFile;
    }
  }, [projectId]);

  // Handle symbol selection and jump to line
  const handleSelectSymbol = async (symbol) => {
    if (!symbol) return;
    setSelectedSymbolId(symbol.id);

    const rangeInfo = {
      start_line: symbol.start_line,
      end_line: symbol.end_line,
      symbol_name: symbol.symbol_name,
      symbol_type: symbol.symbol_type,
    };

    // If file is already open, just update highlight
    if (selectedFile && selectedFile.path === symbol.file_path && fileContent) {
      setTargetRange(rangeInfo);
      return;
    }

    // Otherwise load the file first
    setSelectedFile({ path: symbol.file_path, type: "file" });
    setLoadingContent(true);
    setContentError(null);

    try {
      const data = await api.get(
        `/projects/${projectId}/files/content?path=${encodeURIComponent(symbol.file_path)}`
      );
      setFileContent(data);
      setTargetRange(rangeInfo);
    } catch (err) {
      setContentError(err.message || "Failed to retrieve file content for symbol");
      setFileContent(null);
    } finally {
      setLoadingContent(false);
    }
  };

  // Handle jump to code citation from chat
  const handleJumpToCitation = async (citation) => {
    if (!citation) return;
    const rangeInfo = {
      start_line: citation.start_line,
      end_line: citation.end_line,
      symbol_name: citation.symbol_name,
      symbol_type: citation.symbol_type,
    };

    if (selectedFile && selectedFile.path === citation.file_path && fileContent) {
      setTargetRange(rangeInfo);
      return;
    }

    setSelectedFile({ path: citation.file_path, type: "file" });
    setLoadingContent(true);
    setContentError(null);

    try {
      const data = await api.get(
        `/projects/${projectId}/files/content?path=${encodeURIComponent(citation.file_path)}`
      );
      setFileContent(data);
      setTargetRange(rangeInfo);
    } catch (err) {
      setContentError(err.message || "Failed to retrieve file content for citation");
      setFileContent(null);
    } finally {
      setLoadingContent(false);
    }
  };

  // Start indexing (incremental or initial)
  const handleStartIndexing = async () => {
    setIsIndexing(true);
    try {
      const job = await api.post(`/projects/${projectId}/index`);
      setIndexingJob(job);
      toast.info("Indexing started in background...");
      startPolling();
    } catch (err) {
      setIsIndexing(false);
      toast.error(err.message || "Failed to start indexing");
    }
  };

  // Rebuild indexing (full purge)
  const handleRebuildIndexing = async () => {
    setRebuildModalOpen(false);
    setIsIndexing(true);
    try {
      const job = await api.post(`/projects/${projectId}/index/rebuild`);
      setIndexingJob(job);
      toast.info("Full vector re-indexing started...");
      startPolling();
    } catch (err) {
      setIsIndexing(false);
      toast.error(err.message || "Failed to trigger rebuild");
    }
  };

  // Poll indexing status
  const startPolling = useCallback(() => {
    if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);

    pollIntervalRef.current = setInterval(async () => {
      try {
        const job = await api.get(`/projects/${projectId}/index/status`);
        setIndexingJob(job);

        const statusLower = (job.status || "").toLowerCase();
        if (statusLower === "completed") {
          clearInterval(pollIntervalRef.current);
          setIsIndexing(false);
          toast.success(
            `Indexing completed! Extracted ${job.total_symbols} symbols and ${job.total_chunks} vector chunks.`
          );
          loadProject();
          loadStats();
        } else if (statusLower === "failed") {
          clearInterval(pollIntervalRef.current);
          setIsIndexing(false);
          toast.error(`Indexing failed: ${job.error_message || "Unknown error"}`);
        }
      } catch (err) {
        clearInterval(pollIntervalRef.current);
        setIsIndexing(false);
      }
    }, 1500);
  }, [projectId, toast, loadProject, loadStats]);

  useEffect(() => {
    return () => {
      if (pollIntervalRef.current) clearInterval(pollIntervalRef.current);
    };
  }, []);

  // Handle project deletion
  const handleDeleteProject = async () => {
    setIsDeleting(true);
    try {
      await api.delete(`/projects/${projectId}`);
      toast.success("Project deleted successfully");
      navigate("/dashboard");
    } catch (err) {
      toast.error(err.message || "Failed to delete project");
      setIsDeleting(false);
      setDeleteModalOpen(false);
    }
  };

  if (loadingProject) {
    return (
      <div className="h-[calc(100vh-8rem)] flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted">
          Loading project workspace...
        </span>
      </div>
    );
  }

  if (!project) {
    return (
      <div className="h-[calc(100vh-8rem)] flex flex-col items-center justify-center gap-3 text-center">
        <FolderGit2 className="w-10 h-10 text-content-muted" />
        <h2 className="text-sm font-semibold text-content-primary">
          Project Not Found
        </h2>
        <p className="text-xs text-content-muted">
          The requested project does not exist or you do not have permission to view it.
        </p>
        <Link to="/dashboard">
          <Button variant="secondary" size="sm" leftIcon={ArrowLeft}>
            Back to Dashboard
          </Button>
        </Link>
      </div>
    );
  }

  const isIndexed = Boolean(project.is_indexed);
  const totalSymbols = project.total_symbols || indexingStats?.total_symbols || 0;
  const totalChunks = project.total_chunks || indexingStats?.total_chunks || 0;

  return (
    <div className="h-full flex flex-col gap-3 min-h-0 overflow-hidden animate-in fade-in duration-150">
      {/* Top Workspace Header */}
      <div className="shrink-0 p-3 bg-surface border border-border-subtle rounded-xl flex flex-col gap-2">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <Link
              to="/dashboard"
              className="p-1.5 rounded-lg bg-surface-hover text-content-muted hover:text-content-primary transition-colors shrink-0"
              title="Back to Dashboard"
            >
              <ArrowLeft className="w-4 h-4" />
            </Link>

            <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-primary shrink-0">
              <FolderGit2 className="w-4 h-4" />
            </div>

            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h1 className="text-sm sm:text-base font-bold text-content-primary truncate">
                  {project.name}
                </h1>
                <span
                  className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${
                    project.source_type === "GITHUB"
                      ? "bg-accent-primary/10 text-accent-secondary border-accent-primary/30"
                      : "bg-surface-hover text-content-secondary border-border-subtle"
                  }`}
                >
                  {project.source_type}
                </span>
                <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-surface-hover text-content-muted border border-border-subtle flex items-center gap-1">
                  <GitBranch className="w-2.5 h-2.5" />
                  <span>{project.branch || "main"}</span>
                </span>
              </div>

              {project.description && (
                <p className="text-xs text-content-muted truncate mt-0.5">
                  {project.description}
                </p>
              )}
            </div>
          </div>

          {/* Stats & Actions */}
          <div className="flex items-center gap-2.5 flex-wrap shrink-0">
            {/* Catalog & Lines */}
            <div className="hidden lg:flex items-center gap-3 px-3 py-1.5 rounded-lg bg-canvas border border-border-subtle text-xs font-mono">
              <div>
                <span className="text-content-muted">Files: </span>
                <span className="text-content-primary font-semibold">
                  {project.total_files || fileTree?.total_files || 0}
                </span>
              </div>
              <div className="w-px h-3 bg-border-subtle" />
              <div>
                <span className="text-content-muted">Lines: </span>
                <span className="text-content-primary font-semibold">
                  {(project.total_lines || fileTree?.total_lines || 0).toLocaleString()}
                </span>
              </div>
            </div>

            {/* Indexing Metrics Pill */}
            {isIndexed ? (
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-status-success/10 border border-status-success/30 text-xs font-mono">
                <CheckCircle2 className="w-3.5 h-3.5 text-status-success shrink-0" />
                <span className="text-status-success font-semibold">Indexed</span>
                <span className="text-content-muted">•</span>
                <span className="text-content-primary font-medium" title="AST Symbols">
                  {totalSymbols.toLocaleString()} syms
                </span>
                <span className="text-content-muted">•</span>
                <span className="text-content-primary font-medium" title="ChromaDB Vector Chunks">
                  {totalChunks.toLocaleString()} chunks
                </span>
                <span className="hidden xl:inline text-content-muted text-[10px] pl-1">
                  (all-MiniLM-L6-v2)
                </span>
              </div>
            ) : (
              <div className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs font-mono text-amber-400">
                <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                <span>Not Indexed</span>
              </div>
            )}

            {/* Indexing Action Buttons */}
            {!isIndexed ? (
              <Button
                variant="primary"
                size="sm"
                onClick={handleStartIndexing}
                loading={isIndexing}
                leftIcon={Sparkles}
              >
                Index Repository
              </Button>
            ) : (
              <div className="flex items-center gap-1.5">
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={handleStartIndexing}
                  loading={isIndexing}
                  leftIcon={RefreshCw}
                  title="Incremental re-indexing of modified files"
                >
                  Re-index
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  onClick={() => setRebuildModalOpen(true)}
                  disabled={isIndexing}
                  className="text-content-muted hover:text-content-primary"
                  title="Full rebuild of ChromaDB vector collection"
                >
                  <RotateCcw className="w-3.5 h-3.5" />
                </Button>
              </div>
            )}

            {/* Architecture Analyzer Button */}
            <Link to={`/projects/${projectId}/architecture`}>
              <Button
                variant="secondary"
                size="sm"
                leftIcon={Network}
                title="Open Interactive Architecture Visualizer"
              >
                Architecture
              </Button>
            </Link>

            {/* AI Debugger Button */}
            <Link to={`/projects/${projectId}/debugger`}>
              <Button
                variant="secondary"
                size="sm"
                leftIcon={Bug}
                title="Open AI Debugger & Fix Resolution Workspace"
              >
                Debugger
              </Button>
            </Link>

            {/* Reset Layout Action */}
            <Button
              variant="ghost"
              size="sm"
              onClick={handleResetLayout}
              leftIcon={RotateCcw}
              className="text-content-muted hover:text-content-primary"
              title="Reset Workspace Layout to Defaults"
            >
              Reset Layout
            </Button>

            {/* Explorer Toggle Button */}
            <Button
              variant={showFileTree ? "secondary" : "ghost"}
              size="sm"
              onClick={handleToggleFileTree}
              leftIcon={FolderGit2}
              className={showFileTree ? "border-accent-primary/30 text-content-primary" : "text-content-muted"}
              title="Toggle Explorer pane"
            >
              Explorer
            </Button>

            {/* AI Code Chat Toggle Button */}
            <Button
              variant={showChat ? "primary" : "secondary"}
              size="sm"
              onClick={handleToggleChat}
              leftIcon={Sparkles}
              className={showChat ? "bg-accent-primary text-white" : ""}
              title="Toggle AI Codebase Chat panel"
            >
              Chat
            </Button>

            {/* Delete button */}
            <Button
              variant="ghost"
              size="sm"
              onClick={() => setDeleteModalOpen(true)}
              className="text-status-error hover:bg-status-error/10 hover:text-status-error"
              title="Delete Repository"
            >
              <Trash2 className="w-3.5 h-3.5" />
            </Button>
          </div>
        </div>

        {/* Live Indexing Progress Bar */}
        {isIndexing && (
          <div className="pt-2 border-t border-border-subtle/60 animate-in fade-in duration-150">
            <div className="flex items-center justify-between text-xs font-mono mb-1.5">
              <div className="flex items-center gap-2 text-accent-secondary">
                <RefreshCw className="w-3.5 h-3.5 animate-spin" />
                <span>
                  {indexingJob?.current_stage || "Extracting AST & generating embeddings..."}
                </span>
              </div>
              <span className="text-content-muted">
                {indexingJob?.processed_files || 0} / {indexingJob?.total_files || project.total_files || 0} files (
                {indexingJob?.progress_percentage || 0}%)
              </span>
            </div>
            <div className="w-full h-1.5 bg-canvas rounded-full overflow-hidden border border-border-subtle">
              <div
                className="h-full bg-accent-primary transition-all duration-300 rounded-full"
                style={{ width: `${Math.max(5, indexingJob?.progress_percentage || 5)}%` }}
              />
            </div>
          </div>
        )}
      </div>

      {/* Main Resizable Split Pane Workspace */}
      <div
        ref={workspaceRef}
        className={`flex-1 min-h-0 flex flex-row overflow-hidden relative ${
          isDragging ? "select-none cursor-col-resize" : ""
        }`}
      >
        {/* Fullscreen transparent drag overlay to prevent pointer capture loss */}
        {isDragging && (
          <div className="absolute inset-0 z-50 cursor-col-resize select-none bg-transparent" />
        )}

        {/* Left Pane: Explorer (File Tree or AST Symbols) */}
        {showFileTree && (
          <div
            style={{
              width: `${explorerWidth}px`,
              minWidth: `${MIN_EXPLORER_WIDTH}px`,
              maxWidth: `${MAX_EXPLORER_WIDTH}px`,
            }}
            className="h-full flex flex-col gap-2 min-h-0 overflow-hidden shrink-0 pr-1"
          >
            {/* Tab Selector */}
            <div className="flex items-center p-1 bg-surface border border-border-subtle rounded-xl select-none shrink-0">
              <button
                onClick={() => setActiveTab("files")}
                className={`flex-1 flex items-center justify-center gap-2 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  activeTab === "files"
                    ? "bg-surface-hover text-content-primary shadow-sm"
                    : "text-content-muted hover:text-content-secondary"
                }`}
              >
                <FolderGit2 className="w-3.5 h-3.5" />
                <span>Files</span>
                <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-canvas text-content-muted border border-border-subtle/50">
                  {project.total_files || fileTree?.total_files || 0}
                </span>
              </button>

              <button
                onClick={() => setActiveTab("symbols")}
                className={`flex-1 flex items-center justify-center gap-2 py-1.5 rounded-lg text-xs font-medium transition-all ${
                  activeTab === "symbols"
                    ? "bg-surface-hover text-accent-secondary shadow-sm"
                    : "text-content-muted hover:text-content-secondary"
                }`}
              >
                <Code2 className="w-3.5 h-3.5" />
                <span>Symbols</span>
                {isIndexed && (
                  <span className="text-[10px] font-mono px-1 py-0.2 rounded bg-canvas text-accent-secondary border border-accent-primary/30">
                    {totalSymbols}
                  </span>
                )}
              </button>
            </div>

            {/* Active Tab View */}
            <div className="flex-1 min-h-0 overflow-hidden">
              {activeTab === "files" ? (
                loadingTree ? (
                  <div className="h-full bg-surface border border-border-subtle rounded-xl flex flex-col items-center justify-center gap-2">
                    <LoadingSpinner size="md" />
                    <span className="text-xs font-mono text-content-muted">
                      Loading file tree...
                    </span>
                  </div>
                ) : (
                  <FileTree
                    tree={Array.isArray(fileTree) ? fileTree : fileTree?.children || []}
                    selectedPath={selectedFile?.path}
                    onSelectFile={handleSelectFile}
                    className="h-full"
                  />
                )
              ) : (
                <SymbolExplorer
                  projectId={projectId}
                  isIndexed={isIndexed}
                  onSelectSymbol={handleSelectSymbol}
                  selectedSymbolId={selectedSymbolId}
                  onTriggerIndex={handleStartIndexing}
                  className="h-full"
                />
              )}
            </div>
          </div>
        )}

        {/* Splitter 1: Explorer <-> Editor */}
        {showFileTree && (
          <div
            role="separator"
            tabIndex={0}
            aria-orientation="vertical"
            aria-label="Resize Explorer panel"
            aria-valuenow={explorerWidth}
            aria-valuemin={MIN_EXPLORER_WIDTH}
            aria-valuemax={MAX_EXPLORER_WIDTH}
            onPointerDown={handleExplorerPointerDown}
            onKeyDown={handleExplorerKeyDown}
            className={`w-2.5 -mx-0.5 z-20 flex items-center justify-center cursor-col-resize select-none group touch-none relative transition-colors ${
              isDragging === "explorer" ? "bg-accent-primary/20" : "hover:bg-accent-primary/10"
            }`}
            title="Drag or use Left/Right arrow keys to resize Explorer"
          >
            <div
              className={`w-1 h-8 rounded-full transition-colors ${
                isDragging === "explorer"
                  ? "bg-accent-primary"
                  : "bg-border-subtle group-hover:bg-accent-primary/80"
              }`}
            />
          </div>
        )}

        {/* Center / Middle Pane: Code Viewer (Monaco Editor) */}
        <div
          style={{ minWidth: `${MIN_EDITOR_WIDTH}px` }}
          className="h-full flex-1 min-w-0 overflow-hidden px-1"
        >
          <CodeViewer
            projectId={projectId}
            fileData={fileContent}
            isLoading={loadingContent}
            error={contentError}
            targetRange={targetRange}
            onClearTargetRange={() => {
              setTargetRange(null);
              setSelectedSymbolId(null);
            }}
            className="h-full"
          />
        </div>

        {/* Splitter 2: Editor <-> Chat */}
        {showChat && (
          <div
            role="separator"
            tabIndex={0}
            aria-orientation="vertical"
            aria-label="Resize AI Chat panel"
            aria-valuenow={chatWidth}
            aria-valuemin={MIN_CHAT_WIDTH}
            aria-valuemax={MAX_CHAT_WIDTH}
            onPointerDown={handleChatPointerDown}
            onKeyDown={handleChatKeyDown}
            className={`w-2.5 -mx-0.5 z-20 flex items-center justify-center cursor-col-resize select-none group touch-none relative transition-colors ${
              isDragging === "chat" ? "bg-accent-primary/20" : "hover:bg-accent-primary/10"
            }`}
            title="Drag or use Left/Right arrow keys to resize AI Chat"
          >
            <div
              className={`w-1 h-8 rounded-full transition-colors ${
                isDragging === "chat"
                  ? "bg-accent-primary"
                  : "bg-border-subtle group-hover:bg-accent-primary/80"
              }`}
            />
          </div>
        )}

        {/* Right Pane: AI Codebase Chat with Grounded Citations */}
        {showChat && (
          <div
            style={{
              width: `${chatWidth}px`,
              minWidth: `${MIN_CHAT_WIDTH}px`,
              maxWidth: `${MAX_CHAT_WIDTH}px`,
            }}
            className="h-full flex flex-col min-h-0 overflow-hidden shrink-0 pl-1"
          >
            <ChatPanel
              projectId={projectId}
              projectName={project.name}
              isIndexed={isIndexed}
              onJumpToCitation={handleJumpToCitation}
              className="h-full"
            />
          </div>
        )}
      </div>

      {/* Full Rebuild Confirmation Modal */}
      <Modal
        isOpen={rebuildModalOpen}
        onClose={() => setRebuildModalOpen(false)}
        title="Rebuild Vector Index"
      >
        <div className="space-y-4">
          <p className="text-xs text-content-secondary leading-relaxed">
            Are you sure you want to completely rebuild the vector index for{" "}
            <strong className="text-content-primary">{project.name}</strong>?
          </p>
          <div className="p-3 rounded-lg bg-surface-hover border border-border-subtle text-xs text-content-muted space-y-1.5">
            <p>• All existing ChromaDB vector embeddings for this collection will be purged.</p>
            <p>• All AST symbols and code chunks will be recalculated from source files.</p>
            <p>• This operation runs safely in the background using Apple Silicon MPS acceleration.</p>
          </div>
          <div className="pt-3 border-t border-border-subtle flex justify-end gap-2.5">
            <Button
              variant="secondary"
              onClick={() => setRebuildModalOpen(false)}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={handleRebuildIndexing}
              className="bg-accent-primary hover:bg-accent-secondary text-white"
            >
              Rebuild Index
            </Button>
          </div>
        </div>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        title="Delete Repository"
      >
        <div className="space-y-4">
          <p className="text-xs text-content-secondary leading-relaxed">
            Are you sure you want to delete <strong className="text-content-primary">{project.name}</strong>?
            This will permanently remove the project, its file catalog, AST symbols, and ChromaDB vector embeddings.
          </p>
          <div className="pt-3 border-t border-border-subtle flex justify-end gap-2.5">
            <Button
              variant="secondary"
              onClick={() => setDeleteModalOpen(false)}
              disabled={isDeleting}
            >
              Cancel
            </Button>
            <Button
              variant="primary"
              onClick={handleDeleteProject}
              loading={isDeleting}
              className="bg-status-error hover:bg-status-error/90 border-transparent text-white"
            >
              Delete Project
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
