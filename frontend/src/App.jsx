import React from "react";
import { BrowserRouter, Routes, Route, Navigate } from "react-router-dom";
import { AuthProvider, useAuth } from "./context/AuthContext";
import { ToastProvider } from "./context/ToastContext";
import { AppShell } from "./components/layout/AppShell";
import { LoginPage } from "./pages/LoginPage";
import { RegisterPage } from "./pages/RegisterPage";
import { DashboardPage } from "./pages/DashboardPage";
import { ImportRepoPage } from "./pages/ImportRepoPage";
import { ProjectWorkspace } from "./pages/ProjectWorkspace";
import { ArchitecturePage } from "./pages/ArchitecturePage";
import { DebuggerPage } from "./pages/DebuggerPage";
import { DocumentationPage } from "./pages/DocumentationPage";
import { TestGenerationPage } from "./pages/TestGenerationPage";
import { ProfilePage } from "./pages/ProfilePage";
import { LoadingSpinner } from "./components/ui/LoadingSpinner";

function PrivateRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-canvas flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
        <span className="text-xs font-mono text-content-muted">Verifying developer session...</span>
      </div>
    );
  }

  if (!isAuthenticated) {
    return <Navigate to="/login" replace />;
  }

  return children;
}

function PublicRoute({ children }) {
  const { isAuthenticated, loading } = useAuth();

  if (loading) {
    return (
      <div className="min-h-screen bg-canvas flex flex-col items-center justify-center gap-3">
        <LoadingSpinner size="lg" />
      </div>
    );
  }

  if (isAuthenticated) {
    return <Navigate to="/dashboard" replace />;
  }

  return children;
}

export function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <ToastProvider>
          <Routes>
            {/* Public Auth Routes */}
            <Route
              path="/login"
              element={
                <PublicRoute>
                  <LoginPage />
                </PublicRoute>
              }
            />
            <Route
              path="/register"
              element={
                <PublicRoute>
                  <RegisterPage />
                </PublicRoute>
              }
            />

            {/* Protected Workspace Routes */}
            <Route
              path="/dashboard"
              element={
                <PrivateRoute>
                  <AppShell>
                    <DashboardPage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/import"
              element={
                <PrivateRoute>
                  <AppShell>
                    <ImportRepoPage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/profile"
              element={
                <PrivateRoute>
                  <AppShell>
                    <ProfilePage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/projects/:projectId"
              element={
                <PrivateRoute>
                  <AppShell>
                    <ProjectWorkspace />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/projects/:projectId/architecture"
              element={
                <PrivateRoute>
                  <AppShell>
                    <ArchitecturePage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/projects/:projectId/debugger"
              element={
                <PrivateRoute>
                  <AppShell>
                    <DebuggerPage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/projects/:projectId/documentation"
              element={
                <PrivateRoute>
                  <AppShell>
                    <DocumentationPage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            <Route
              path="/projects/:projectId/test-generation"
              element={
                <PrivateRoute>
                  <AppShell>
                    <TestGenerationPage />
                  </AppShell>
                </PrivateRoute>
              }
            />

            {/* Default fallback route */}
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Routes>
        </ToastProvider>
      </AuthProvider>
    </BrowserRouter>
  );
}

export default App;
