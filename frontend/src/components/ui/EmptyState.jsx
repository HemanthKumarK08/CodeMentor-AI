import React from "react";
import { FolderGit2 } from "lucide-react";
import { Button } from "./Button";

export function EmptyState({
  icon: Icon = FolderGit2,
  title = "No items found",
  description = "Get started by creating your first item.",
  actionLabel,
  onAction,
  className = "",
}) {
  return (
    <div
      className={`flex flex-col items-center justify-center p-8 md:p-12 text-center rounded-xl border border-dashed border-border-subtle bg-surface/30 ${className}`}
    >
      <div className="w-12 h-12 rounded-full bg-surface-hover flex items-center justify-center text-accent-secondary mb-4 ring-8 ring-surface-hover/30">
        <Icon className="w-6 h-6" />
      </div>
      <h3 className="text-base font-medium text-content-primary mb-1.5">{title}</h3>
      <p className="text-sm text-content-secondary max-w-sm mb-6 leading-relaxed">
        {description}
      </p>
      {actionLabel && onAction && (
        <Button variant="primary" onClick={onAction}>
          {actionLabel}
        </Button>
      )}
    </div>
  );
}
