import React, { useState, useEffect } from "react";
import { useLocation } from "react-router-dom";
import { Sidebar } from "./Sidebar";
import { TopBar } from "./TopBar";

const SIDEBAR_COLLAPSED_KEY = "codementor_sidebar_collapsed";

export function AppShell({ children }) {
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(() => {
    try {
      return localStorage.getItem(SIDEBAR_COLLAPSED_KEY) === "true";
    } catch {
      return false;
    }
  });

  const location = useLocation();
  const isWorkspace = location.pathname.startsWith("/projects/");

  const handleToggleCollapse = () => {
    setSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem(SIDEBAR_COLLAPSED_KEY, String(next));
      } catch {}
      return next;
    });
  };

  return (
    <div
      className={`${
        isWorkspace ? "h-screen overflow-hidden" : "min-h-screen"
      } bg-canvas text-content-primary flex`}
    >
      {/* Sidebar navigation */}
      <Sidebar
        isOpen={sidebarOpen}
        onClose={() => setSidebarOpen(false)}
        isCollapsed={sidebarCollapsed}
        onToggleCollapse={handleToggleCollapse}
      />

      {/* Backdrop for mobile sidebar */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-black/60 backdrop-blur-sm md:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Main Content Area */}
      <div
        className={`flex-1 flex flex-col transition-all duration-300 min-w-0 ${
          sidebarCollapsed ? "md:pl-[72px]" : "md:pl-64"
        } ${isWorkspace ? "h-screen overflow-hidden" : ""}`}
      >
        <TopBar onOpenSidebar={() => setSidebarOpen(true)} />
        <main
          className={
            isWorkspace
              ? "flex-1 p-3 md:p-4 w-full overflow-hidden flex flex-col min-h-0"
              : "flex-1 p-4 md:p-8 max-w-7xl w-full mx-auto overflow-y-auto"
          }
        >
          {children}
        </main>
      </div>
    </div>
  );
}
