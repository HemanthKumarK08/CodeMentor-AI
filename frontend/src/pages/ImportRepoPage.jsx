import React, { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import {
  UploadCloud,
  FolderGit2,
  GitBranch,
  FileArchive,
  CheckCircle2,
  AlertCircle,
  Loader2,
  ArrowRight,
  ShieldCheck,
  X,
  FileCode,
} from "lucide-react";
import { Button } from "../components/ui/Button";
import { Input } from "../components/ui/Input";
import { useToast } from "../context/ToastContext";
import { api } from "../services/api";

export function ImportRepoPage() {
  const [activeTab, setActiveTab] = useState("zip"); // "zip" | "github"

  // ZIP form state
  const [selectedFile, setSelectedFile] = useState(null);
  const [zipProjectName, setZipProjectName] = useState("");
  const [zipDescription, setZipDescription] = useState("");
  const [isDragging, setIsDragging] = useState(false);
  const fileInputRef = useRef(null);

  // GitHub form state
  const [githubUrl, setGithubUrl] = useState("");
  const [githubBranch, setGithubBranch] = useState("main");
  const [githubProjectName, setGithubProjectName] = useState("");
  const [githubDescription, setGithubDescription] = useState("");

  // Ingestion tracking state
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [activeProjectId, setActiveProjectId] = useState(null);
  const [ingestionStatus, setIngestionStatus] = useState(null);
  const [ingestionError, setIngestionError] = useState(null);

  const toast = useToast();
  const navigate = useNavigate();

  // Poll project status if an import is actively progressing
  useEffect(() => {
    let intervalId = null;

    if (activeProjectId && ingestionStatus?.status !== "READY" && ingestionStatus?.status !== "FAILED") {
      intervalId = setInterval(async () => {
        try {
          const statusData = await api.get(`/projects/${activeProjectId}/status`);
          setIngestionStatus(statusData);

          if (statusData.status === "READY") {
            clearInterval(intervalId);
            toast.success("Repository ingestion completed successfully!");
          } else if (statusData.status === "FAILED") {
            clearInterval(intervalId);
            setIngestionError(statusData.error || "Ingestion pipeline encountered a failure.");
            toast.error(statusData.error || "Import failed");
          }
        } catch (err) {
          clearInterval(intervalId);
          setIngestionError(err.message || "Failed to poll project status");
        }
      }, 800);
    }

    return () => {
      if (intervalId) clearInterval(intervalId);
    };
  }, [activeProjectId, ingestionStatus?.status]);

  // Handle Drag & Drop
  const handleDragOver = (e) => {
    e.preventDefault();
    setIsDragging(true);
  };

  const handleDragLeave = () => {
    setIsDragging(false);
  };

  const handleDrop = (e) => {
    e.preventDefault();
    setIsDragging(false);
    const files = e.dataTransfer.files;
    if (files && files.length > 0) {
      handleFileSelection(files[0]);
    }
  };

  const handleFileSelection = (file) => {
    if (!file.name.toLowerCase().endsWith(".zip")) {
      toast.error("Invalid file format. Please upload a .zip archive.");
      return;
    }
    if (file.size > 50 * 1024 * 1024) {
      toast.error("File exceeds maximum allowed upload size of 50 MB.");
      return;
    }
    setSelectedFile(file);
    if (!zipProjectName) {
      setZipProjectName(file.name.replace(/\.[^/.]+$/, ""));
    }
  };

  // Submit ZIP upload
  const handleZipSubmit = async (e) => {
    e.preventDefault();
    if (!selectedFile) {
      toast.error("Please select a ZIP file to upload.");
      return;
    }

    setIsSubmitting(true);
    setIngestionError(null);

    const formData = new FormData();
    formData.append("file", selectedFile);
    if (zipProjectName.trim()) {
      formData.append("name", zipProjectName.trim());
    }
    if (zipDescription.trim()) {
      formData.append("description", zipDescription.trim());
    }

    try {
      const res = await api.post("/projects/import/zip", formData);
      setActiveProjectId(res.id);
      setIngestionStatus({
        status: "EXTRACTING",
        stage: "Validating archive and unpacking files",
        progress_percentage: 20,
      });
      toast.info("Upload received. Ingestion running in background...");
    } catch (err) {
      setIngestionError(err.message || "ZIP upload failed");
      toast.error(err.message || "Upload failed");
    } finally {
      setIsSubmitting(false);
    }
  };

  // Submit GitHub import
  const handleGithubSubmit = async (e) => {
    e.preventDefault();
    if (!githubUrl.trim()) {
      toast.error("Please enter a public GitHub repository URL.");
      return;
    }

    const githubRegex = /^https:\/\/(?:www\.)?github\.com\/[A-Za-z0-9_.-]+\/[A-Za-z0-9_.-]+(?:\.git)?\/?$/;
    if (!githubRegex.test(githubUrl.trim())) {
      toast.error("Invalid GitHub URL. Must be in format: https://github.com/owner/repo");
      return;
    }

    setIsSubmitting(true);
    setIngestionError(null);

    try {
      const res = await api.post("/projects/import/github", {
        repo_url: githubUrl.trim(),
        branch: githubBranch.trim() || "main",
        name: githubProjectName.trim() || undefined,
        description: githubDescription.trim() || undefined,
      });
      setActiveProjectId(res.id);
      setIngestionStatus({
        status: "CLONING",
        stage: "Executing shallow Git clone from GitHub",
        progress_percentage: 20,
      });
      toast.info("Cloning repository in background...");
    } catch (err) {
      setIngestionError(err.message || "GitHub import failed");
      toast.error(err.message || "Import failed");
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="max-w-4xl mx-auto space-y-8 animate-in fade-in duration-150">
      {/* View Header */}
      <div className="pb-6 border-b border-border-subtle">
        <h1 className="text-xl sm:text-2xl font-bold text-content-primary tracking-tight">
          Import Repository
        </h1>
        <p className="text-xs sm:text-sm text-content-secondary mt-1">
          Upload a ZIP archive or import a public GitHub repository to begin automated codebase analysis.
        </p>
      </div>

      {/* Ingestion Progress Panel (When active) */}
      {activeProjectId && (
        <div className="bg-surface border border-accent-primary/40 rounded-xl p-6 shadow-dropdown relative overflow-hidden animate-in slide-in-from-top-4 duration-200">
          <div className="flex items-center justify-between mb-4">
            <div className="flex items-center gap-3">
              {ingestionStatus?.status === "READY" ? (
                <div className="w-8 h-8 rounded-full bg-status-success/15 text-status-success flex items-center justify-center">
                  <CheckCircle2 className="w-5 h-5" />
                </div>
              ) : ingestionStatus?.status === "FAILED" ? (
                <div className="w-8 h-8 rounded-full bg-status-error/15 text-status-error flex items-center justify-center">
                  <AlertCircle className="w-5 h-5" />
                </div>
              ) : (
                <div className="w-8 h-8 rounded-full bg-accent-primary/15 text-accent-primary flex items-center justify-center">
                  <Loader2 className="w-5 h-5 animate-spin" />
                </div>
              )}
              <div>
                <h3 className="text-sm font-semibold text-content-primary">
                  {ingestionStatus?.status === "READY"
                    ? "Repository Ingestion Complete"
                    : ingestionStatus?.status === "FAILED"
                    ? "Ingestion Pipeline Failed"
                    : "Processing Repository..."}
                </h3>
                <p className="text-xs text-content-secondary mt-0.5">
                  {ingestionStatus?.stage || "Initializing pipeline stages"}
                </p>
              </div>
            </div>

            {ingestionStatus?.status === "READY" && (
              <Button
                variant="primary"
                rightIcon={ArrowRight}
                onClick={() => navigate(`/projects/${activeProjectId}`)}
              >
                Open in Codebase Explorer
              </Button>
            )}
          </div>

          {/* Progress Bar */}
          <div className="w-full bg-canvas/80 rounded-full h-2 overflow-hidden border border-border-subtle mb-4">
            <div
              className={`h-full transition-all duration-300 rounded-full ${
                ingestionStatus?.status === "FAILED"
                  ? "bg-status-error"
                  : ingestionStatus?.status === "READY"
                  ? "bg-status-success"
                  : "bg-accent-primary"
              }`}
              style={{ width: `${ingestionStatus?.progress_percentage || 15}%` }}
            />
          </div>

          {/* Stage Badges */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 text-xs">
            <div className="flex items-center gap-2 p-2 rounded bg-surface-hover/50 text-content-secondary">
              <ShieldCheck className="w-3.5 h-3.5 text-accent-secondary shrink-0" />
              <span>Path & ZIP Bomb Guard</span>
            </div>
            <div className="flex items-center gap-2 p-2 rounded bg-surface-hover/50 text-content-secondary">
              <FileCode className="w-3.5 h-3.5 text-accent-secondary shrink-0" />
              <span>Sensitive File Filter</span>
            </div>
            <div className="flex items-center gap-2 p-2 rounded bg-surface-hover/50 text-content-secondary">
              <CheckCircle2 className="w-3.5 h-3.5 text-accent-secondary shrink-0" />
              <span>SQL Code Preserved</span>
            </div>
            <div className="flex items-center gap-2 p-2 rounded bg-surface-hover/50 text-content-secondary">
              <FolderGit2 className="w-3.5 h-3.5 text-accent-secondary shrink-0" />
              <span>{ingestionStatus?.total_files || 0} Files Cataloged</span>
            </div>
          </div>

          {ingestionError && (
            <div className="mt-4 p-3 rounded-md bg-status-error/10 border border-status-error/30 text-xs text-status-error">
              {ingestionError}
            </div>
          )}
        </div>
      )}

      {/* Ingestion Method Tabs */}
      <div className="bg-surface border border-border-subtle rounded-xl overflow-hidden shadow-card">
        <div className="flex border-b border-border-subtle bg-sidebar/50">
          <button
            type="button"
            onClick={() => setActiveTab("zip")}
            className={`flex items-center gap-2 px-6 py-3.5 text-xs font-semibold border-b-2 transition-colors ${
              activeTab === "zip"
                ? "border-accent-primary text-accent-primary bg-surface"
                : "border-transparent text-content-secondary hover:text-content-primary hover:bg-surface-hover"
            }`}
          >
            <FileArchive className="w-4 h-4" />
            <span>Upload ZIP Archive</span>
          </button>
          <button
            type="button"
            onClick={() => setActiveTab("github")}
            className={`flex items-center gap-2 px-6 py-3.5 text-xs font-semibold border-b-2 transition-colors ${
              activeTab === "github"
                ? "border-accent-primary text-accent-primary bg-surface"
                : "border-transparent text-content-secondary hover:text-content-primary hover:bg-surface-hover"
            }`}
          >
            <FolderGit2 className="w-4 h-4" />
            <span>Public GitHub Repository</span>
          </button>
        </div>

        <div className="p-6 sm:p-8">
          {/* TAB 1: ZIP UPLOAD */}
          {activeTab === "zip" && (
            <form onSubmit={handleZipSubmit} className="space-y-6">
              {/* Dropzone */}
              <div
                onDragOver={handleDragOver}
                onDragLeave={handleDragLeave}
                onDrop={handleDrop}
                onClick={() => fileInputRef.current?.click()}
                className={`border-2 border-dashed rounded-xl p-8 sm:p-12 text-center cursor-pointer transition-all duration-150 flex flex-col items-center justify-center ${
                  isDragging
                    ? "border-accent-primary bg-accent-primary/10 scale-[1.01]"
                    : selectedFile
                    ? "border-status-success/50 bg-status-success/5"
                    : "border-border-subtle hover:border-border-muted bg-canvas/30 hover:bg-canvas/50"
                }`}
              >
                <input
                  ref={fileInputRef}
                  type="file"
                  accept=".zip"
                  className="hidden"
                  onChange={(e) => {
                    if (e.target.files && e.target.files.length > 0) {
                      handleFileSelection(e.target.files[0]);
                    }
                  }}
                />

                <div className="w-12 h-12 rounded-full bg-surface flex items-center justify-center text-accent-primary border border-border-subtle mb-4 shadow-sm">
                  {selectedFile ? (
                    <FileArchive className="w-6 h-6 text-status-success" />
                  ) : (
                    <UploadCloud className="w-6 h-6" />
                  )}
                </div>

                {selectedFile ? (
                  <div className="space-y-1">
                    <p className="text-sm font-semibold text-content-primary flex items-center gap-2 justify-center">
                      <span>{selectedFile.name}</span>
                      <span className="text-[11px] font-mono text-content-muted">
                        ({(selectedFile.size / (1024 * 1024)).toFixed(2)} MB)
                      </span>
                    </p>
                    <p className="text-xs text-status-success font-medium">
                      Archive selected and ready for extraction
                    </p>
                  </div>
                ) : (
                  <div className="space-y-1.5">
                    <p className="text-sm font-medium text-content-primary">
                      Drag and drop your project ZIP archive here, or{" "}
                      <span className="text-accent-secondary underline">browse files</span>
                    </p>
                    <p className="text-xs text-content-muted max-w-sm mx-auto">
                      Maximum archive size: 50 MB (extracted up to 250 MB, 2,000 files).
                      Sensitive files (.env, keys) will be automatically excluded.
                    </p>
                  </div>
                )}
              </div>

              {selectedFile && (
                <div className="flex items-center justify-between p-3 rounded-lg bg-surface-hover/40 border border-border-subtle text-xs">
                  <div className="flex items-center gap-2">
                    <FileArchive className="w-4 h-4 text-accent-secondary" />
                    <span className="font-medium text-content-primary">{selectedFile.name}</span>
                  </div>
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      setSelectedFile(null);
                      setZipProjectName("");
                    }}
                    className="text-content-muted hover:text-status-error p-1 rounded"
                  >
                    <X className="w-4 h-4" />
                  </button>
                </div>
              )}

              {/* Optional Metadata */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <Input
                  label="Project Display Name"
                  placeholder="my-fastapi-service"
                  value={zipProjectName}
                  onChange={(e) => setZipProjectName(e.target.value)}
                  disabled={isSubmitting}
                />
                <Input
                  label="Description (Optional)"
                  placeholder="Microservice for backend inventory"
                  value={zipDescription}
                  onChange={(e) => setZipDescription(e.target.value)}
                  disabled={isSubmitting}
                />
              </div>

              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full sm:w-auto"
                disabled={!selectedFile || isSubmitting}
                isLoading={isSubmitting}
                rightIcon={ArrowRight}
              >
                Upload and Ingest Project
              </Button>
            </form>
          )}

          {/* TAB 2: GITHUB REPO IMPORT */}
          {activeTab === "github" && (
            <form onSubmit={handleGithubSubmit} className="space-y-6">
              <div className="space-y-4">
                <Input
                  label="Public GitHub Repository URL"
                  placeholder="https://github.com/octocat/Hello-World"
                  leftIcon={FolderGit2}
                  value={githubUrl}
                  onChange={(e) => setGithubUrl(e.target.value)}
                  disabled={isSubmitting}
                  helperText="Only public HTTPS repositories on github.com are accepted."
                  required
                />

                <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
                  <Input
                    label="Git Branch (Default: main)"
                    placeholder="main"
                    leftIcon={GitBranch}
                    value={githubBranch}
                    onChange={(e) => setGithubBranch(e.target.value)}
                    disabled={isSubmitting}
                  />
                  <Input
                    label="Project Display Name (Optional)"
                    placeholder="octocat-project"
                    value={githubProjectName}
                    onChange={(e) => setGithubProjectName(e.target.value)}
                    disabled={isSubmitting}
                  />
                  <Input
                    label="Description (Optional)"
                    placeholder="Sample project"
                    value={githubDescription}
                    onChange={(e) => setGithubDescription(e.target.value)}
                    disabled={isSubmitting}
                  />
                </div>
              </div>

              {/* Security Safeguard Callout */}
              <div className="p-4 rounded-lg bg-surface-hover/30 border border-border-subtle space-y-2 text-xs text-content-secondary">
                <div className="flex items-center gap-2 text-content-primary font-medium">
                  <ShieldCheck className="w-4 h-4 text-status-success" />
                  <span>Secure Shallow Clone Isolation</span>
                </div>
                <p className="leading-relaxed">
                  The repository will be shallow-cloned (<code className="font-mono text-accent-secondary">--depth 1</code>) with Git hooks, package scripts, and submodules disabled. No imported code is ever compiled or executed.
                </p>
              </div>

              <Button
                type="submit"
                variant="primary"
                size="lg"
                className="w-full sm:w-auto"
                disabled={!githubUrl.trim() || isSubmitting}
                isLoading={isSubmitting}
                rightIcon={ArrowRight}
              >
                Clone and Ingest from GitHub
              </Button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
