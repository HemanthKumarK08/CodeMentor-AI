import React, { createContext, useContext, useState, useCallback, useMemo } from "react";
import { CheckCircle2, AlertCircle, AlertTriangle, Info, X } from "lucide-react";

const ToastContext = createContext(null);

export function ToastProvider({ children }) {
  const [toasts, setToasts] = useState([]);

  const showToast = useCallback((message, type = "info", duration = 4000) => {
    const id = Date.now() + Math.random().toString(36).substring(2, 9);
    setToasts((prev) => [...prev, { id, message, type }]);

    if (duration > 0) {
      setTimeout(() => {
        setToasts((prev) => prev.filter((t) => t.id !== id));
      }, duration);
    }
  }, []);

  const removeToast = useCallback((id) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const success = useCallback((msg, duration) => showToast(msg, "success", duration), [showToast]);
  const error = useCallback((msg, duration) => showToast(msg, "error", duration), [showToast]);
  const warning = useCallback((msg, duration) => showToast(msg, "warning", duration), [showToast]);
  const info = useCallback((msg, duration) => showToast(msg, "info", duration), [showToast]);

  const toast = useMemo(() => ({
    success,
    error,
    warning,
    info,
    remove: removeToast,
  }), [success, error, warning, info, removeToast]);

  return (
    <ToastContext.Provider value={toast}>
      {children}
      {/* Toast container */}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none">
        {toasts.map((t) => {
          const config = {
            success: {
              icon: CheckCircle2,
              border: "border-status-success/40",
              text: "text-status-success",
              bar: "bg-status-success",
            },
            error: {
              icon: AlertCircle,
              border: "border-status-error/40",
              text: "text-status-error",
              bar: "bg-status-error",
            },
            warning: {
              icon: AlertTriangle,
              border: "border-status-warning/40",
              text: "text-status-warning",
              bar: "bg-status-warning",
            },
            info: {
              icon: Info,
              border: "border-status-info/40",
              text: "text-status-info",
              bar: "bg-status-info",
            },
          }[t.type] || {
            icon: Info,
            border: "border-border-muted",
            text: "text-content-secondary",
            bar: "bg-border-muted",
          };

          const IconComponent = config.icon;

          return (
            <div
              key={t.id}
              className={`pointer-events-auto flex items-start gap-3 p-3.5 bg-surface border ${config.border} rounded-lg shadow-dropdown relative overflow-hidden animate-in slide-in-from-bottom-2 duration-150`}
            >
              <div className={`absolute left-0 top-0 bottom-0 w-1 ${config.bar}`} />
              <IconComponent className={`w-4 h-4 mt-0.5 shrink-0 ${config.text}`} />
              <p className="text-xs text-content-primary flex-1 leading-relaxed">
                {t.message}
              </p>
              <button
                onClick={() => removeToast(t.id)}
                className="text-content-muted hover:text-content-primary p-0.5 rounded transition-colors"
              >
                <X className="w-3.5 h-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error("useToast must be used within a ToastProvider");
  }
  return context;
}
