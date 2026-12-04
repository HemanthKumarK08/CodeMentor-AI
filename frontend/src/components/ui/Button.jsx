import React from "react";
import { Loader2 } from "lucide-react";

export function Button({
  children,
  variant = "primary",
  size = "md",
  isLoading = false,
  loading,
  disabled = false,
  leftIcon: LeftIcon,
  rightIcon: RightIcon,
  className = "",
  type = "button",
  ...props
}) {
  const isBusy = Boolean(isLoading || loading);
  const baseStyles =
    "inline-flex items-center justify-center font-medium transition-all duration-150 rounded-md focus:outline-none focus:ring-2 focus:ring-accent-primary/40 disabled:opacity-50 disabled:cursor-not-allowed select-none";

  const variants = {
    primary:
      "bg-accent-primary hover:bg-accent-primary-hover text-white shadow-sm active:scale-[0.98]",
    secondary:
      "bg-surface hover:bg-surface-hover text-content-primary border border-border-subtle active:scale-[0.98]",
    outline:
      "bg-transparent hover:bg-surface-hover text-content-primary border border-border-subtle hover:border-border-muted active:scale-[0.98]",
    ghost:
      "bg-transparent hover:bg-surface-hover text-content-secondary hover:text-content-primary active:scale-[0.98]",
    danger:
      "bg-status-error/15 text-status-error border border-status-error/30 hover:bg-status-error/25 active:scale-[0.98]",
  };

  const sizes = {
    sm: "text-xs px-2.5 py-1.5 gap-1.5",
    md: "text-sm px-3.5 py-2 gap-2",
    lg: "text-base px-5 py-2.5 gap-2.5",
  };

  return (
    <button
      type={type}
      disabled={disabled || isBusy}
      className={`${baseStyles} ${variants[variant] || variants.primary} ${sizes[size] || sizes.md} ${className}`}
      {...props}
    >
      {isBusy ? (
        <Loader2 className="w-4 h-4 animate-spin text-current" />
      ) : LeftIcon ? (
        <LeftIcon className="w-4 h-4 text-current" />
      ) : null}
      <span>{children}</span>
      {!isLoading && RightIcon && <RightIcon className="w-4 h-4 text-current" />}
    </button>
  );
}
