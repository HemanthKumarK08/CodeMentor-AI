import React, { forwardRef } from "react";

export const Input = forwardRef(function Input(
  {
    id,
    label,
    error,
    helperText,
    type = "text",
    leftIcon: LeftIcon,
    rightElement,
    mono = false,
    className = "",
    ...props
  },
  ref
) {
  const inputId = id || (label ? `input-${label.toLowerCase().replace(/[^a-z0-9]/g, "-")}` : undefined);

  return (
    <div className="w-full flex flex-col gap-1.5">
      {label && (
        <label
          htmlFor={inputId}
          className="text-xs font-medium text-content-secondary flex items-center justify-between"
        >
          <span>{label}</span>
        </label>
      )}
      <div className="relative flex items-center">
        {LeftIcon && (
          <div className="absolute left-3 text-content-muted pointer-events-none">
            <LeftIcon className="w-4 h-4" />
          </div>
        )}
        <input
          ref={ref}
          id={inputId}
          type={type}
          className={`w-full bg-surface border ${
            error
              ? "border-status-error/80 focus:border-status-error focus:ring-1 focus:ring-status-error/30"
              : "border-border-subtle hover:border-border-muted focus:border-accent-primary focus:ring-1 focus:ring-accent-primary/40"
          } text-content-primary placeholder:text-content-muted text-sm rounded-md transition-colors duration-150 py-2 ${
            LeftIcon ? "pl-9" : "pl-3"
          } ${rightElement ? "pr-10" : "pr-3"} ${
            mono ? "font-mono" : "font-sans"
          } focus:outline-none disabled:opacity-50 disabled:cursor-not-allowed ${className}`}
          {...props}
        />
        {rightElement && (
          <div className="absolute right-2.5 flex items-center text-content-muted">
            {rightElement}
          </div>
        )}
      </div>
      {error ? (
        <span className="text-xs text-status-error flex items-center gap-1">
          {error}
        </span>
      ) : helperText ? (
        <span className="text-xs text-content-muted">{helperText}</span>
      ) : null}
    </div>
  );
});
