import React from "react";
import { ChevronRight, Home } from "lucide-react";
import { Link, useLocation } from "react-router-dom";

export function Breadcrumb({ items = [] }) {
  const location = useLocation();

  const defaultItems = [
    { label: "Home", href: "/dashboard", icon: Home },
    ...(location.pathname === "/dashboard"
      ? [{ label: "Dashboard" }]
      : location.pathname
          .split("/")
          .filter(Boolean)
          .map((seg, idx, arr) => ({
            label: seg.charAt(0).toUpperCase() + seg.slice(1).replace("-", " "),
            href: idx < arr.length - 1 ? `/${arr.slice(0, idx + 1).join("/")}` : undefined,
          }))),
  ];

  const breadcrumbs = items.length > 0 ? items : defaultItems;

  return (
    <nav className="flex items-center gap-1.5 text-xs text-content-muted">
      {breadcrumbs.map((item, idx) => {
        const isLast = idx === breadcrumbs.length - 1;
        const Icon = item.icon;

        return (
          <React.Fragment key={idx}>
            {idx > 0 && <ChevronRight className="w-3.5 h-3.5 text-content-muted/60 shrink-0" />}
            {item.href && !isLast ? (
              <Link
                to={item.href}
                className="flex items-center gap-1 hover:text-content-primary transition-colors py-0.5"
              >
                {Icon && <Icon className="w-3.5 h-3.5" />}
                <span>{item.label}</span>
              </Link>
            ) : (
              <span className={`flex items-center gap-1 ${isLast ? "text-content-primary font-medium" : ""}`}>
                {Icon && <Icon className="w-3.5 h-3.5" />}
                <span>{item.label}</span>
              </span>
            )}
          </React.Fragment>
        );
      })}
    </nav>
  );
}
