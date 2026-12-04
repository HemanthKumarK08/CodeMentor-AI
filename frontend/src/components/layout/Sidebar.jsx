import React from "react";
import { Link, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  FolderGit2,
  MessageSquareCode,
  Network,
  Bug,
  FileCode2,
  TestTube2,
  ShieldCheck,
  Settings,
  UploadCloud,
  LogOut,
  Terminal,
  ChevronLeft,
  ChevronRight,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";

export function Sidebar({ isOpen, onClose, isCollapsed = false, onToggleCollapse }) {
  const location = useLocation();
  const { user, logout } = useAuth();

  const projectMatch = location.pathname.match(/\/projects\/([^/]+)/);
  const currentProjectId = projectMatch ? projectMatch[1] : null;
  const isFilesActive = Boolean(currentProjectId && location.pathname === `/projects/${currentProjectId}`);
  const isArchActive = Boolean(currentProjectId && location.pathname.includes("/architecture"));
  const isDebuggerActive = Boolean(currentProjectId && location.pathname.includes("/debugger"));
  const isDocActive = Boolean(currentProjectId && location.pathname.includes("/documentation"));
  const isTestGenActive = Boolean(currentProjectId && location.pathname.includes("/test-generation"));

  const navigation = [
    {
      group: "Overview",
      items: [
        { name: "Dashboard", href: "/dashboard", icon: LayoutDashboard, active: location.pathname === "/dashboard" },
        { name: "Import Repository", href: "/import", icon: UploadCloud, active: location.pathname === "/import" },
        { name: "Profile & Settings", href: "/profile", icon: Settings, active: location.pathname === "/profile" },
      ],
    },
    {
      group: "Intelligence Suite",
      items: [
        {
          name: "Codebase & RAG Chat",
          icon: FolderGit2,
          href: currentProjectId ? `/projects/${currentProjectId}` : "/dashboard",
          active: isFilesActive,
          badge: currentProjectId ? "Active" : undefined,
        },
        {
          name: "Architecture Analyzer",
          icon: Network,
          href: currentProjectId ? `/projects/${currentProjectId}/architecture` : "/dashboard",
          active: isArchActive,
          badge: currentProjectId ? "Active" : undefined,
        },
        {
          name: "AI Debugger",
          icon: Bug,
          href: currentProjectId ? `/projects/${currentProjectId}/debugger` : "/dashboard",
          active: isDebuggerActive,
          badge: currentProjectId ? "Active" : undefined,
        },
        {
          name: "Documentation",
          icon: FileCode2,
          href: currentProjectId ? `/projects/${currentProjectId}/documentation` : "/dashboard",
          active: isDocActive,
          badge: currentProjectId ? "Active" : undefined,
        },
        {
          name: "Test Generator",
          icon: TestTube2,
          href: currentProjectId ? `/projects/${currentProjectId}/test-generation` : "/dashboard",
          active: isTestGenActive,
          badge: currentProjectId ? "Active" : undefined,
        },
      ],
    },
  ];

  return (
    <aside
      className={`fixed inset-y-0 left-0 z-40 bg-sidebar border-r border-border-subtle flex flex-col justify-between transition-all duration-300 md:translate-x-0 ${
        isOpen ? "translate-x-0" : "-translate-x-full"
      } ${isCollapsed ? "w-64 md:w-[72px]" : "w-64"}`}
      aria-label="Main Navigation"
    >
      <div>
        {/* Brand Header */}
        <div
          className={`h-14 px-3.5 flex items-center ${
            isCollapsed ? "md:justify-center justify-between px-3" : "justify-between"
          } border-b border-border-subtle`}
        >
          {!isCollapsed ? (
            <>
              <div className="flex items-center gap-2.5 overflow-hidden">
                <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-primary shadow-glow shrink-0">
                  <Terminal className="w-4 h-4" />
                </div>
                <div className="truncate">
                  <h1 className="text-sm font-semibold text-content-primary tracking-tight flex items-center gap-1.5">
                    <span>CodeMentor</span>
                    <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-accent-primary/20 text-accent-secondary border border-accent-primary/30">
                      AI
                    </span>
                  </h1>
                  <p className="text-[11px] text-content-muted truncate">Codebase Intelligence</p>
                </div>
              </div>
              {onToggleCollapse && (
                <button
                  type="button"
                  onClick={onToggleCollapse}
                  className="hidden md:flex p-1.5 rounded-lg text-content-muted hover:text-content-primary hover:bg-surface-hover transition-colors shrink-0"
                  title="Collapse navigation sidebar"
                  aria-label="Collapse navigation sidebar"
                >
                  <ChevronLeft className="w-4 h-4" />
                </button>
              )}
            </>
          ) : (
            <div className="flex items-center justify-center w-full">
              {onToggleCollapse ? (
                <button
                  type="button"
                  onClick={onToggleCollapse}
                  className="w-9 h-9 rounded-lg bg-accent-primary/10 hover:bg-accent-primary/20 border border-accent-primary/30 flex items-center justify-center text-accent-primary shadow-glow transition-all group"
                  title="Expand navigation sidebar"
                  aria-label="Expand navigation sidebar"
                >
                  <Terminal className="w-4 h-4 group-hover:hidden" />
                  <ChevronRight className="w-4 h-4 hidden group-hover:block" />
                </button>
              ) : (
                <div className="w-8 h-8 rounded-lg bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-primary shadow-glow">
                  <Terminal className="w-4 h-4" />
                </div>
              )}
            </div>
          )}
        </div>

        {/* Navigation Groups */}
        <nav
          className={`p-3 space-y-4 overflow-y-auto max-h-[calc(100vh-140px)] ${
            isCollapsed ? "md:px-2 md:space-y-3" : ""
          }`}
        >
          {navigation.map((section, sIdx) => (
            <div key={sIdx}>
              {!isCollapsed ? (
                <h2 className="px-3 text-[11px] font-medium text-content-muted uppercase tracking-wider mb-1.5">
                  {section.group}
                </h2>
              ) : (
                sIdx > 0 && <div className="hidden md:block my-2 border-t border-border-subtle/50 mx-1" />
              )}
              <ul className="space-y-0.5">
                {section.items.map((item, iIdx) => {
                  const Icon = item.icon;
                  if (item.href) {
                    return (
                      <li key={iIdx}>
                        <Link
                          to={item.href}
                          title={item.name}
                          onClick={() => onClose && onClose()}
                          className={`flex items-center ${
                            isCollapsed
                              ? "md:justify-center md:px-0 md:py-2.5 px-3 py-2 justify-between"
                              : "justify-between px-3 py-2"
                          } rounded-md text-xs font-medium transition-colors relative group ${
                            item.active
                              ? "bg-accent-primary/15 text-accent-primary border border-accent-primary/30"
                              : "text-content-secondary hover:text-content-primary hover:bg-surface-hover"
                          }`}
                        >
                          <div className={`flex items-center ${isCollapsed ? "md:gap-0 gap-2.5" : "gap-2.5"}`}>
                            <Icon className="w-4 h-4 shrink-0" />
                            <span className={isCollapsed ? "md:hidden" : ""}>{item.name}</span>
                          </div>
                          {item.badge && (
                            isCollapsed ? (
                              <span className="hidden md:block absolute top-1.5 right-1.5 w-1.5 h-1.5 rounded-full bg-accent-secondary" />
                            ) : (
                              <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-accent-primary/20 text-accent-secondary border border-accent-primary/30">
                                {item.badge}
                              </span>
                            )
                          )}
                        </Link>
                      </li>
                    );
                  }

                  return (
                    <li key={iIdx}>
                      <div
                        title={item.name}
                        className={`flex items-center ${
                          isCollapsed
                            ? "md:justify-center md:px-0 md:py-2.5 px-3 py-2 justify-between"
                            : "justify-between px-3 py-2"
                        } rounded-md text-xs font-medium text-content-muted/70 cursor-not-allowed group`}
                      >
                        <div className={`flex items-center ${isCollapsed ? "md:gap-0 gap-2.5" : "gap-2.5"}`}>
                          <Icon className="w-4 h-4 shrink-0 text-content-muted/60" />
                          <span className={isCollapsed ? "md:hidden" : ""}>{item.name}</span>
                        </div>
                        {item.upcoming && !isCollapsed && (
                          <span className="text-[10px] font-mono px-1.5 py-0.2 rounded bg-surface border border-border-subtle text-content-muted">
                            {item.upcoming}
                          </span>
                        )}
                      </div>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </nav>
      </div>

      {/* User Footer */}
      <div className={`p-3 border-t border-border-subtle bg-sidebar/50 ${isCollapsed ? "md:p-2" : ""}`}>
        {!isCollapsed ? (
          <div className="flex items-center justify-between p-2 rounded-lg bg-surface/40 border border-border-subtle hover:border-border-muted transition-colors">
            <Link
              to="/profile"
              onClick={() => onClose && onClose()}
              title="View Profile & Settings"
              className="flex items-center gap-2.5 min-w-0 flex-1 hover:opacity-90 transition-opacity"
            >
              <div className="w-7 h-7 rounded-full bg-accent-primary/20 text-accent-secondary border border-accent-primary/40 flex items-center justify-center font-medium text-xs shrink-0">
                {user?.full_name ? user.full_name.charAt(0).toUpperCase() : user?.email?.charAt(0).toUpperCase() || "D"}
              </div>
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium text-content-primary truncate">
                  {user?.full_name || "Developer"}
                </p>
                <p className="text-[11px] text-content-muted truncate font-mono">
                  {user?.email || ""}
                </p>
              </div>
            </Link>
            <button
              onClick={logout}
              title="Log Out"
              aria-label="Log Out"
              className="text-content-muted hover:text-status-error p-1.5 rounded-md hover:bg-surface-hover transition-colors shrink-0 cursor-pointer ml-1"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        ) : (
          <div className="flex md:flex-col items-center justify-between md:justify-center gap-2 p-1 rounded-lg bg-surface/40 border border-border-subtle">
            <Link
              to="/profile"
              onClick={() => onClose && onClose()}
              className="w-7 h-7 rounded-full bg-accent-primary/20 text-accent-secondary border border-accent-primary/40 flex items-center justify-center font-medium text-xs shrink-0 hover:scale-105 transition-transform"
              title={`Profile & Settings: ${user?.full_name || "Developer"} (${user?.email || ""})`}
            >
              {user?.full_name ? user.full_name.charAt(0).toUpperCase() : user?.email?.charAt(0).toUpperCase() || "D"}
            </Link>
            <button
              onClick={logout}
              title="Log Out"
              aria-label="Log Out"
              className="text-content-muted hover:text-status-error p-1.5 rounded-md hover:bg-surface-hover transition-colors shrink-0 cursor-pointer"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        )}
      </div>
    </aside>
  );
}
