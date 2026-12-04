import React, { useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  FolderGit2,
  UploadCloud,
  FileCode,
  Sparkles,
  GitBranch,
  Layers,
  ArrowUpRight,
  Database,
  Shield,
  Clock,
  Trash2,
  ExternalLink,
  CheckCircle2,
  AlertCircle,
  Loader2,
} from "lucide-react";
import { Button } from "../components/ui/Button";
import { Modal } from "../components/ui/Modal";
import { EmptyState } from "../components/ui/EmptyState";
import { LoadingSpinner } from "../components/ui/LoadingSpinner";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

export function DashboardPage() {
  const { user } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [deleteModalOpen, setDeleteModalOpen] = useState(false);
  const [projectToDelete, setProjectToDelete] = useState(null);
  const [isDeleting, setIsDeleting] = useState(false);

  // Fetch projects on mount
  useEffect(() => {
    loadProjects();
  }, []);

  const loadProjects = async () => {
    setLoading(true);
    try {
      const data = await api.get("/projects");
      setProjects(data);
    } catch (err) {
      toast.error(err.message || "Failed to load projects");
    } finally {
      setLoading(false);
    }
  };

  // Open delete confirmation modal
  const handleConfirmDelete = (project, e) => {
    e.stopPropagation();
    setProjectToDelete(project);
    setDeleteModalOpen(true);
  };

  // Delete project
  const handleDeleteProject = async () => {
    if (!projectToDelete) return;
    setIsDeleting(true);
    try {
      await api.delete(`/projects/${projectToDelete.id}`);
      toast.success(`Project "${projectToDelete.name}" deleted successfully.`);
      setProjects((prev) => prev.filter((p) => p.id !== projectToDelete.id));
      setDeleteModalOpen(false);
      setProjectToDelete(null);
    } catch (err) {
      toast.error(err.message || "Failed to delete project");
    } finally {
      setIsDeleting(false);
    }
  };

  // Calculate actual statistics from imported projects
  const totalFiles = projects.reduce((acc, p) => acc + (p.total_files || 0), 0);
  const totalLines = projects.reduce((acc, p) => acc + (p.total_lines || 0), 0);
  const totalSymbols = projects.reduce((acc, p) => acc + (p.total_symbols || 0), 0);
  const totalChunks = projects.reduce((acc, p) => acc + (p.total_chunks || 0), 0);

  const metrics = [
    {
      label: "Active Projects",
      value: projects.length.toString(),
      detail: projects.length === 1 ? "1 repository loaded" : `${projects.length} repositories loaded`,
      icon: FolderGit2,
    },
    {
      label: "Cataloged Files",
      value: totalFiles.toLocaleString(),
      detail: `${totalLines.toLocaleString()} source lines`,
      icon: FileCode,
    },
    {
      label: "AST Symbols",
      value: totalSymbols.toLocaleString(),
      detail: "Functions, classes & SQL",
      icon: Layers,
    },
    {
      label: "Vector Chunks",
      value: totalChunks.toLocaleString(),
      detail: "all-MiniLM-L6-v2 (ChromaDB)",
      icon: Sparkles,
    },
  ];

  const upcomingPhases = [
    {
      phase: "Phase 3",
      title: "Tree-sitter AST & Vector Indexing",
      desc: "Multi-language code parsing, function/class chunking, and ChromaDB vector indexing.",
      icon: CheckCircle2,
      status: "Completed (Phase 3 Head)",
    },
    {
      phase: "Phase 4",
      title: "Grounded RAG Codebase Chat",
      desc: "Multi-turn codebase Q&A with exact file citations and line numbers.",
      icon: CheckCircle2,
      status: "Completed (Phase 4 Head)",
    },
    {
      phase: "Phase 5",
      title: "Architecture Visualizer",
      desc: "Interactive dependency graph and automated architectural documentation.",
      icon: Database,
      status: "Upcoming (Days 11–12)",
    },
    {
      phase: "Phase 6",
      title: "Static Security & AI Debugger",
      desc: "Automated vulnerability scanning and stack trace root-cause explanation.",
      icon: Shield,
      status: "Upcoming (Days 13–14)",
    },
  ];

  return (
    <div className="space-y-8 animate-in fade-in duration-150">
      {/* Welcome Banner */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-6 border-b border-border-subtle">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-content-primary tracking-tight">
            Welcome, {user?.full_name || "Developer"}
          </h1>
          <p className="text-xs sm:text-sm text-content-secondary mt-1">
            CodeMentor AI workspace foundation initialized with MySQL and secure repository vault.
          </p>
        </div>
        <div className="flex items-center gap-2.5">
          <Link to="/import">
            <Button variant="primary" leftIcon={UploadCloud}>
              Import Repository
            </Button>
          </Link>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        {metrics.map((item, idx) => {
          const Icon = item.icon;
          return (
            <div
              key={idx}
              className="p-4 sm:p-5 bg-surface border border-border-subtle rounded-xl shadow-card flex flex-col justify-between"
            >
              <div className="flex items-center justify-between text-content-muted mb-3">
                <span className="text-xs font-medium text-content-secondary">{item.label}</span>
                <div className="w-7 h-7 rounded-md bg-surface-hover flex items-center justify-center text-accent-secondary">
                  <Icon className="w-3.5 h-3.5" />
                </div>
              </div>
              <div>
                <span className="text-2xl font-bold text-content-primary tracking-tight font-mono">
                  {item.value}
                </span>
                <p className="text-[11px] text-content-muted mt-1">{item.detail}</p>
              </div>
            </div>
          );
        })}
      </div>

      {/* Active Projects Section */}
      <div className="space-y-4">
        <div className="flex items-center justify-between">
          <h2 className="text-sm font-semibold text-content-primary flex items-center gap-2">
            <span>Imported Repositories</span>
            <span className="text-[11px] font-mono px-2 py-0.5 rounded-full bg-surface border border-border-subtle text-content-muted">
              {projects.length}
            </span>
          </h2>
          {projects.length > 0 && (
            <Link
              to="/import"
              className="text-xs text-accent-secondary hover:text-accent-primary flex items-center gap-1 font-medium transition-colors"
            >
              <span>+ Import another</span>
            </Link>
          )}
        </div>

        {loading ? (
          <div className="p-12 bg-surface/40 border border-border-subtle rounded-xl flex flex-col items-center justify-center gap-3">
            <LoadingSpinner size="lg" />
            <span className="text-xs font-mono text-content-muted">Loading repository catalog...</span>
          </div>
        ) : projects.length === 0 ? (
          <EmptyState
            icon={FolderGit2}
            title="No repositories imported yet"
            description="Import a software project via ZIP file upload or public GitHub repository to explore its architecture and inspect source code."
            actionLabel="Import Repository"
            onAction={() => navigate("/import")}
          />
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {projects.map((proj) => {
              const isReady = proj.status === "READY";
              const isFailed = proj.status === "FAILED";
              const isScanning = proj.status === "SCANNING" || proj.status === "CLONING" || proj.status === "EXTRACTING";

              return (
                <div
                  key={proj.id}
                  onClick={() => isReady && navigate(`/projects/${proj.id}`)}
                  className={`p-5 bg-surface border border-border-subtle rounded-xl flex flex-col justify-between transition-all group ${
                    isReady
                      ? "hover:border-accent-primary/40 hover:shadow-card-hover cursor-pointer"
                      : "opacity-80"
                  }`}
                >
                  <div>
                    {/* Top row: badge + delete */}
                    <div className="flex items-center justify-between gap-2 mb-3">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <span
                          className={`text-[10px] font-mono px-2 py-0.5 rounded-full border ${
                            proj.source_type === "GITHUB"
                              ? "bg-accent-primary/10 text-accent-secondary border-accent-primary/30"
                              : "bg-surface-hover text-content-secondary border-border-subtle"
                          }`}
                        >
                          {proj.source_type}
                        </span>
                        <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-surface-hover text-content-muted border border-border-subtle flex items-center gap-1">
                          <GitBranch className="w-2.5 h-2.5" />
                          <span>{proj.branch || "main"}</span>
                        </span>
                        {proj.is_indexed ? (
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-status-success/10 text-status-success border border-status-success/30 flex items-center gap-1">
                            <CheckCircle2 className="w-2.5 h-2.5" />
                            <span>Indexed ({proj.total_symbols || 0} syms)</span>
                          </span>
                        ) : (
                          <span className="text-[10px] font-mono px-2 py-0.5 rounded-full bg-amber-500/10 text-amber-400 border border-amber-500/30 flex items-center gap-1">
                            <AlertCircle className="w-2.5 h-2.5" />
                            <span>Unindexed</span>
                          </span>
                        )}
                      </div>

                      <button
                        onClick={(e) => handleConfirmDelete(proj, e)}
                        title="Delete Repository"
                        className="opacity-0 group-hover:opacity-100 p-1.5 rounded-md text-content-muted hover:text-status-error hover:bg-surface-hover transition-all"
                      >
                        <Trash2 className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Title & Description */}
                    <h3 className="text-sm font-bold text-content-primary group-hover:text-accent-secondary transition-colors truncate">
                      {proj.name}
                    </h3>
                    <p className="text-xs text-content-secondary line-clamp-2 mt-1 leading-relaxed">
                      {proj.description || "No description provided."}
                    </p>
                  </div>

                  {/* Metadata bottom bar */}
                  <div className="pt-4 mt-4 border-t border-border-subtle flex items-center justify-between text-xs">
                    <div className="flex items-center gap-3 font-mono text-[11px] text-content-muted">
                      <span>{proj.total_files || 0} files</span>
                      <span>•</span>
                      <span>{(proj.total_lines || 0).toLocaleString()} lines</span>
                    </div>

                    <div className="flex items-center gap-1.5">
                      {isReady && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-status-success/10 text-status-success border border-status-success/20 flex items-center gap-1">
                          <CheckCircle2 className="w-3 h-3" />
                          <span>READY</span>
                        </span>
                      )}
                      {isScanning && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-accent-primary/10 text-accent-secondary border border-accent-primary/20 flex items-center gap-1">
                          <Loader2 className="w-3 h-3 animate-spin" />
                          <span>{proj.status_stage || "Processing"}</span>
                        </span>
                      )}
                      {isFailed && (
                        <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-status-error/10 text-status-error border border-status-error/20 flex items-center gap-1">
                          <AlertCircle className="w-3 h-3" />
                          <span>FAILED</span>
                        </span>
                      )}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>

      {/* Development Roadmap Preview */}
      <div className="space-y-4 pt-4">
        <div className="flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-content-primary flex items-center gap-2">
              <Clock className="w-4 h-4 text-accent-secondary" />
              <span>Implementation Roadmap & Milestones</span>
            </h2>
            <p className="text-xs text-content-muted mt-0.5">
              Phase 2 Repository Ingestion active. Subsequent modules will unlock sequentially.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {upcomingPhases.map((phase, idx) => {
            const Icon = phase.icon;
            return (
              <div
                key={idx}
                className="p-4 bg-surface/50 border border-border-subtle rounded-xl flex items-start gap-3.5 hover:border-border-muted transition-colors"
              >
                <div className="w-8 h-8 rounded-lg bg-surface flex items-center justify-center text-accent-primary shrink-0 border border-border-subtle mt-0.5">
                  <Icon className="w-4 h-4" />
                </div>
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2 mb-1">
                    <h3 className="text-xs font-semibold text-content-primary truncate">
                      {phase.title}
                    </h3>
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-accent-secondary whitespace-nowrap">
                      {phase.phase}
                    </span>
                  </div>
                  <p className="text-xs text-content-secondary leading-relaxed mb-2">
                    {phase.desc}
                  </p>
                  <span className="text-[11px] font-medium text-content-muted flex items-center gap-1">
                    <span className="w-1.5 h-1.5 rounded-full bg-status-warning inline-block" />
                    <span>{phase.status}</span>
                  </span>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Delete Confirmation Modal */}
      <Modal
        isOpen={deleteModalOpen}
        onClose={() => setDeleteModalOpen(false)}
        title="Delete Repository"
      >
        <div className="space-y-4">
          <p className="text-xs text-content-secondary leading-relaxed">
            Are you sure you want to delete <strong className="text-content-primary">{projectToDelete?.name}</strong>?
            This will permanently remove the project catalog, file records, and storage directory.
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
