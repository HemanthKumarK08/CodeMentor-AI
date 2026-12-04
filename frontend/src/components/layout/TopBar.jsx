import React, { useState, useEffect, useRef } from "react";
import { useLocation, useNavigate, Link } from "react-router-dom";
import { Menu, Search, ChevronDown, Sparkles, FolderGit2, Check, Plus, ExternalLink, User, LogOut, Settings } from "lucide-react";
import { Breadcrumb } from "./Breadcrumb";
import { api } from "../../services/api";
import { useAuth } from "../../context/AuthContext";

export function TopBar({ onOpenSidebar }) {
  const location = useLocation();
  const navigate = useNavigate();
  const { user, logout } = useAuth();
  const [projects, setProjects] = useState([]);
  const [isOpen, setIsOpen] = useState(false);
  const [userMenuOpen, setUserMenuOpen] = useState(false);
  const [loading, setLoading] = useState(false);
  const [aiModel, setAiModel] = useState("Gemini Engine");
  const dropdownRef = useRef(null);
  const userMenuRef = useRef(null);

  const projectMatch = location.pathname.match(/\/projects\/([^/]+)/);
  const currentProjectId = projectMatch ? projectMatch[1] : null;

  useEffect(() => {
    let isMounted = true;
    async function fetchMetadata() {
      try {
        setLoading(true);
        const [projectsData, healthData] = await Promise.allSettled([
          api.get("/projects"),
          api.get("/health"),
        ]);

        if (isMounted && projectsData.status === "fulfilled" && Array.isArray(projectsData.value)) {
          setProjects(projectsData.value);
        }
        if (isMounted && healthData.status === "fulfilled" && healthData.value?.ai_model) {
          const raw = healthData.value.ai_model;
          const formatted = raw
            .split("-")
            .map((w) => w.charAt(0).toUpperCase() + w.slice(1))
            .join(" ");
          setAiModel(formatted);
        }
      } catch (err) {
        // Silently handle if unauthenticated or network error
      } finally {
        if (isMounted) setLoading(false);
      }
    }
    fetchMetadata();
    return () => {
      isMounted = false;
    };
  }, []);

  // Handle click outside to close dropdowns
  useEffect(() => {
    function handleClickOutside(event) {
      if (dropdownRef.current && !dropdownRef.current.contains(event.target)) {
        setIsOpen(false);
      }
      if (userMenuRef.current && !userMenuRef.current.contains(event.target)) {
        setUserMenuOpen(false);
      }
    }
    if (isOpen || userMenuOpen) {
      document.addEventListener("mousedown", handleClickOutside);
    }
    return () => {
      document.removeEventListener("mousedown", handleClickOutside);
    };
  }, [isOpen, userMenuOpen]);

  // Handle ESC key to close
  useEffect(() => {
    function handleKeyDown(e) {
      if (e.key === "Escape") {
        if (isOpen) setIsOpen(false);
        if (userMenuOpen) setUserMenuOpen(false);
      }
    }
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [isOpen, userMenuOpen]);

  const currentProject = projects.find((p) => String(p.id) === String(currentProjectId));
  const activeLabel = currentProject?.name || (currentProjectId ? `Project #${currentProjectId}` : "codementor-workspace");

  const handleSelectProject = (projectId) => {
    setIsOpen(false);
    if (location.pathname.includes("/architecture")) {
      navigate(`/projects/${projectId}/architecture`);
    } else if (location.pathname.includes("/debugger")) {
      navigate(`/projects/${projectId}/debugger`);
    } else if (location.pathname.includes("/documentation")) {
      navigate(`/projects/${projectId}/documentation`);
    } else if (location.pathname.includes("/test-generation")) {
      navigate(`/projects/${projectId}/test-generation`);
    } else {
      navigate(`/projects/${projectId}`);
    }
  };

  return (
    <header className="h-14 bg-canvas border-b border-border-subtle flex items-center justify-between px-4 md:px-6 sticky top-0 z-30">
      <div className="flex items-center gap-3">
        {/* Mobile menu trigger */}
        <button
          onClick={onOpenSidebar}
          className="md:hidden text-content-secondary hover:text-content-primary p-1.5 rounded-md hover:bg-surface-hover"
          aria-label="Toggle navigation menu"
        >
          <Menu className="w-5 h-5" />
        </button>

        {/* Workspace Project Selector Dropdown */}
        <div className="relative" ref={dropdownRef}>
          <button
            type="button"
            onClick={() => setIsOpen(!isOpen)}
            aria-haspopup="listbox"
            aria-expanded={isOpen}
            className="hidden sm:flex items-center gap-2 px-2.5 py-1.5 bg-surface border border-border-subtle hover:border-border-muted rounded-md text-xs font-medium text-content-secondary hover:text-content-primary cursor-pointer transition-colors focus:outline-none focus:ring-1 focus:ring-accent-primary"
          >
            <span className={`w-2 h-2 rounded-full inline-block ${currentProject ? "bg-status-success" : "bg-accent-primary"}`}></span>
            <span className="font-mono text-content-primary max-w-[160px] truncate">{activeLabel}</span>
            <ChevronDown className={`w-3.5 h-3.5 text-content-muted transition-transform duration-150 ${isOpen ? "rotate-180" : ""}`} />
          </button>

          {isOpen && (
            <div
              className="absolute left-0 mt-1.5 w-64 rounded-lg bg-surface border border-border-subtle shadow-xl z-50 py-1.5 animate-in fade-in slide-in-from-top-1 duration-100"
              role="listbox"
            >
              <div className="px-3 py-1.5 text-[10px] font-mono text-content-muted uppercase tracking-wider border-b border-border-subtle flex items-center justify-between">
                <span>Switch Repository</span>
                <span>{projects.length} loaded</span>
              </div>

              <div className="max-h-60 overflow-y-auto py-1">
                {projects.length === 0 ? (
                  <div className="px-3 py-2 text-xs text-content-muted text-center">
                    {loading ? "Loading repositories..." : "No repositories found"}
                  </div>
                ) : (
                  projects.map((proj) => {
                    const isSelected = String(proj.id) === String(currentProjectId);
                    return (
                      <button
                        key={proj.id}
                        type="button"
                        onClick={() => handleSelectProject(proj.id)}
                        className={`w-full flex items-center justify-between px-3 py-2 text-xs transition-colors text-left ${
                          isSelected
                            ? "bg-accent-primary/10 text-accent-primary font-medium"
                            : "text-content-secondary hover:bg-surface-hover hover:text-content-primary"
                        }`}
                        role="option"
                        aria-selected={isSelected}
                      >
                        <div className="flex items-center gap-2 min-w-0">
                          <FolderGit2 className="w-3.5 h-3.5 shrink-0 text-content-muted" />
                          <span className="truncate font-mono">{proj.name}</span>
                        </div>
                        {isSelected && <Check className="w-3.5 h-3.5 shrink-0 text-accent-primary ml-2" />}
                      </button>
                    );
                  })
                )}
              </div>

              <div className="border-t border-border-subtle pt-1 mt-1 px-1">
                <Link
                  to="/import"
                  onClick={() => setIsOpen(false)}
                  className="flex items-center gap-2 px-2.5 py-1.5 rounded-md text-xs font-medium text-accent-primary hover:bg-accent-primary/10 transition-colors"
                >
                  <Plus className="w-3.5 h-3.5" />
                  <span>Import New Repository</span>
                </Link>
              </div>
            </div>
          )}
        </div>

        <div className="hidden lg:block h-4 w-px bg-border-subtle" />

        {/* Breadcrumb Navigation */}
        <Breadcrumb />
      </div>

      <div className="flex items-center gap-3">
        {/* Quick Search Palette Trigger */}
        <button
          type="button"
          onClick={() => {
            if (currentProjectId) {
              navigate(`/projects/${currentProjectId}`);
            } else {
              navigate("/dashboard");
            }
          }}
          className="hidden md:flex items-center gap-3 px-3 py-1.5 bg-surface border border-border-subtle rounded-md text-xs text-content-muted hover:text-content-secondary hover:border-border-muted transition-colors cursor-pointer"
        >
          <span className="flex items-center gap-1.5">
            <Search className="w-3.5 h-3.5" />
            <span>Search files or symbols...</span>
          </span>
          <kbd className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-canvas border border-border-subtle text-content-muted">
            ⌘K
          </kbd>
        </button>

        {/* Gemini Engine Indicator */}
        <div
          className="flex items-center gap-1.5 px-2.5 py-1 bg-accent-primary/10 border border-accent-primary/25 rounded-full text-[11px] font-mono text-accent-secondary"
          title={`Configured AI Provider: ${aiModel}`}
        >
          <Sparkles className="w-3 h-3 text-accent-primary animate-pulse" />
          <span>{aiModel}</span>
        </div>

        {/* User Profile Avatar & Menu */}
        <div className="relative" ref={userMenuRef}>
          <button
            type="button"
            onClick={() => setUserMenuOpen(!userMenuOpen)}
            aria-haspopup="menu"
            aria-expanded={userMenuOpen}
            className="flex items-center gap-2 p-1 rounded-lg hover:bg-surface-hover border border-transparent hover:border-border-subtle transition-all cursor-pointer focus:outline-none focus:ring-1 focus:ring-accent-primary"
            title="Account & Profile Settings"
            aria-label="Account & Profile Settings"
          >
            <div className="w-7 h-7 rounded-full bg-accent-primary/20 text-accent-secondary border border-accent-primary/40 flex items-center justify-center font-medium text-xs shrink-0 shadow-sm">
              {user?.full_name ? user.full_name.charAt(0).toUpperCase() : user?.email?.charAt(0).toUpperCase() || "D"}
            </div>
            <span className="hidden xl:inline text-xs font-medium text-content-primary max-w-[120px] truncate">
              {user?.full_name || "Developer"}
            </span>
            <ChevronDown className={`w-3 h-3 text-content-muted transition-transform duration-150 ${userMenuOpen ? "rotate-180" : ""}`} />
          </button>

          {userMenuOpen && (
            <div
              className="absolute right-0 mt-1.5 w-60 rounded-xl bg-surface border border-border-subtle shadow-xl z-50 py-1.5 animate-in fade-in slide-in-from-top-1 duration-100"
              role="menu"
            >
              <div className="px-3.5 py-2.5 border-b border-border-subtle">
                <p className="text-xs font-semibold text-content-primary truncate">
                  {user?.full_name || "Developer"}
                </p>
                <p className="text-[11px] text-content-muted font-mono truncate mt-0.5">
                  {user?.email || ""}
                </p>
                <div className="flex items-center gap-1.5 mt-1.5">
                  <span className="w-1.5 h-1.5 rounded-full bg-status-success animate-pulse" />
                  <span className="text-[10px] text-status-success font-medium">Active Session</span>
                </div>
              </div>

              <div className="py-1">
                <Link
                  to="/profile"
                  onClick={() => setUserMenuOpen(false)}
                  className="flex items-center gap-2.5 px-3.5 py-2 text-xs text-content-secondary hover:text-content-primary hover:bg-surface-hover transition-colors"
                  role="menuitem"
                >
                  <User className="w-4 h-4 text-accent-primary shrink-0" />
                  <span>Profile & Account Settings</span>
                </Link>

                <Link
                  to="/dashboard"
                  onClick={() => setUserMenuOpen(false)}
                  className="flex items-center gap-2.5 px-3.5 py-2 text-xs text-content-secondary hover:text-content-primary hover:bg-surface-hover transition-colors"
                  role="menuitem"
                >
                  <FolderGit2 className="w-4 h-4 text-content-muted shrink-0" />
                  <span>Workspace Dashboard</span>
                </Link>
              </div>

              <div className="border-t border-border-subtle pt-1 px-1">
                <button
                  type="button"
                  onClick={() => {
                    setUserMenuOpen(false);
                    logout();
                  }}
                  className="w-full flex items-center gap-2.5 px-3 py-1.5 rounded-md text-xs text-status-error hover:bg-status-error/10 transition-colors text-left cursor-pointer"
                  role="menuitem"
                >
                  <LogOut className="w-3.5 h-3.5 shrink-0" />
                  <span>Log Out</span>
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
