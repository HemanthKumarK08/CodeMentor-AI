import React, { useState, useEffect, useCallback } from "react";
import {
  Code2,
  Search,
  Filter,
  Layers,
  Sparkles,
  RefreshCw,
  FileCode2,
  Box,
  Braces,
  Database,
  Terminal,
  ExternalLink,
} from "lucide-react";
import { LoadingSpinner } from "../ui/LoadingSpinner";
import { api } from "../../services/api";

const SYMBOL_TYPES = [
  { value: "", label: "All Types" },
  { value: "function", label: "Functions" },
  { value: "class", label: "Classes" },
  { value: "method", label: "Methods" },
  { value: "interface", label: "Interfaces" },
  { value: "type", label: "Types" },
  { value: "sql_statement", label: "SQL" },
];

const LANGUAGES = [
  { value: "", label: "All Languages" },
  { value: "python", label: "Python" },
  { value: "javascript", label: "JavaScript" },
  { value: "typescript", label: "TypeScript" },
  { value: "java", label: "Java" },
  { value: "sql", label: "SQL" },
];

function getSymbolTypeStyle(type = "") {
  const t = type.toLowerCase();
  if (t === "class" || t === "interface" || t === "type") {
    return {
      badge: "bg-purple-500/10 text-purple-400 border-purple-500/30",
      icon: Box,
    };
  }
  if (t === "function" || t === "async_function" || t === "method" || t === "constructor") {
    return {
      badge: "bg-emerald-500/10 text-emerald-400 border-emerald-500/30",
      icon: Braces,
    };
  }
  if (t === "table" || t === "view" || t === "index" || t === "sql_statement") {
    return {
      badge: "bg-amber-500/10 text-amber-400 border-amber-500/30",
      icon: Database,
    };
  }
  return {
    badge: "bg-blue-500/10 text-blue-400 border-blue-500/30",
    icon: Code2,
  };
}

export function SymbolExplorer({
  projectId,
  isIndexed = false,
  onSelectSymbol,
  selectedSymbolId = null,
  onTriggerIndex,
  className = "",
}) {
  const [symbols, setSymbols] = useState([]);
  const [totalSymbols, setTotalSymbols] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [search, setSearch] = useState("");
  const [selectedType, setSelectedType] = useState("");
  const [selectedLanguage, setSelectedLanguage] = useState("");
  const [page, setPage] = useState(1);
  const limit = 100;

  const fetchSymbols = useCallback(async () => {
    if (!projectId || !isIndexed) {
      setSymbols([]);
      setTotalSymbols(0);
      return;
    }

    setLoading(true);
    setError(null);
    try {
      const params = new URLSearchParams();
      params.set("page", page.toString());
      params.set("limit", limit.toString());
      if (search.trim()) params.set("search", search.trim());
      if (selectedType) params.set("symbol_type", selectedType);
      if (selectedLanguage) params.set("language", selectedLanguage);

      const data = await api.get(`/projects/${projectId}/symbols?${params.toString()}`);
      setSymbols(data.symbols || []);
      setTotalSymbols(data.total || 0);
    } catch (err) {
      setError(err.message || "Failed to load symbols");
    } finally {
      setLoading(false);
    }
  }, [projectId, isIndexed, page, search, selectedType, selectedLanguage]);

  useEffect(() => {
    fetchSymbols();
  }, [fetchSymbols]);

  if (!isIndexed) {
    return (
      <div
        className={`h-full bg-surface border border-border-subtle rounded-xl flex flex-col items-center justify-center p-6 text-center ${className}`}
      >
        <div className="w-12 h-12 rounded-xl bg-accent-primary/10 border border-accent-primary/30 flex items-center justify-center text-accent-secondary mb-3 shadow-card">
          <Code2 className="w-6 h-6" />
        </div>
        <h3 className="text-sm font-bold text-content-primary mb-1">
          AST Symbols Not Indexed
        </h3>
        <p className="text-xs text-content-secondary max-w-xs mb-4 leading-relaxed">
          Index this repository to extract functions, classes, interfaces, and SQL statements with Tree-sitter.
        </p>
        {onTriggerIndex && (
          <button
            onClick={onTriggerIndex}
            className="flex items-center gap-2 px-3 py-1.5 rounded-lg bg-accent-primary hover:bg-accent-secondary text-white text-xs font-medium transition-all shadow-sm"
          >
            <Sparkles className="w-3.5 h-3.5" />
            <span>Index Repository</span>
          </button>
        )}
      </div>
    );
  }

  return (
    <div className={`h-full bg-surface border border-border-subtle rounded-xl flex flex-col overflow-hidden ${className}`}>
      {/* Header */}
      <div className="p-3 border-b border-border-subtle bg-sidebar/50 space-y-2">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Code2 className="w-4 h-4 text-accent-secondary" />
            <span className="text-xs font-bold text-content-primary">AST Symbols</span>
            <span className="text-[10px] font-mono px-1.5 py-0.2 rounded-full bg-surface-hover text-content-muted border border-border-subtle">
              {totalSymbols.toLocaleString()}
            </span>
          </div>
          <button
            onClick={fetchSymbols}
            disabled={loading}
            className="p-1 text-content-muted hover:text-content-primary transition-colors rounded hover:bg-surface-hover"
            title="Refresh Symbols"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>

        {/* Search Input */}
        <div className="relative">
          <Search className="w-3.5 h-3.5 text-content-muted absolute left-2.5 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            placeholder="Search functions, classes..."
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
            className="w-full pl-8 pr-2 py-1.5 text-xs bg-canvas border border-border-subtle rounded-lg text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary/50 transition-colors"
          />
        </div>

        {/* Filters Row */}
        <div className="grid grid-cols-2 gap-1.5">
          <select
            value={selectedType}
            onChange={(e) => {
              setSelectedType(e.target.value);
              setPage(1);
            }}
            className="px-2 py-1 text-[11px] bg-canvas border border-border-subtle rounded-md text-content-secondary focus:outline-none focus:border-accent-primary/50"
          >
            {SYMBOL_TYPES.map((t) => (
              <option key={t.value} value={t.value}>
                {t.label}
              </option>
            ))}
          </select>

          <select
            value={selectedLanguage}
            onChange={(e) => {
              setSelectedLanguage(e.target.value);
              setPage(1);
            }}
            className="px-2 py-1 text-[11px] bg-canvas border border-border-subtle rounded-md text-content-secondary focus:outline-none focus:border-accent-primary/50"
          >
            {LANGUAGES.map((l) => (
              <option key={l.value} value={l.value}>
                {l.label}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Symbols List */}
      <div className="flex-1 overflow-y-auto divide-y divide-border-subtle/50">
        {loading && symbols.length === 0 ? (
          <div className="h-48 flex flex-col items-center justify-center gap-2">
            <LoadingSpinner size="md" />
            <span className="text-[11px] font-mono text-content-muted">Loading symbols...</span>
          </div>
        ) : error ? (
          <div className="p-4 text-center">
            <p className="text-xs text-status-error mb-2">{error}</p>
            <button
              onClick={fetchSymbols}
              className="text-xs text-accent-secondary hover:underline"
            >
              Retry
            </button>
          </div>
        ) : symbols.length === 0 ? (
          <div className="p-6 text-center text-xs text-content-muted">
            No symbols found matching your criteria.
          </div>
        ) : (
          symbols.map((symbol) => {
            const { badge, icon: Icon } = getSymbolTypeStyle(symbol.symbol_type);
            const isSelected = selectedSymbolId === symbol.id;

            return (
              <div
                key={symbol.id}
                onClick={() => onSelectSymbol && onSelectSymbol(symbol)}
                className={`p-2.5 cursor-pointer transition-all ${
                  isSelected
                    ? "bg-accent-primary/10 border-l-2 border-accent-primary"
                    : "hover:bg-surface-hover/80"
                }`}
              >
                <div className="flex items-start justify-between gap-1 mb-1">
                  <div className="min-w-0 flex items-center gap-1.5">
                    <Icon className="w-3.5 h-3.5 shrink-0 text-content-muted" />
                    <span className="text-xs font-mono font-medium text-content-primary truncate">
                      {symbol.parent_symbol && (
                        <span className="text-content-muted font-normal">
                          {symbol.parent_symbol}.
                        </span>
                      )}
                      {symbol.symbol_name}
                    </span>
                  </div>

                  <span
                    className={`text-[9px] font-mono uppercase px-1.5 py-0.5 rounded border shrink-0 ${badge}`}
                  >
                    {symbol.symbol_type}
                  </span>
                </div>

                <div className="flex items-center justify-between text-[10px] font-mono text-content-muted">
                  <span className="truncate max-w-[170px]" title={symbol.file_path}>
                    {symbol.file_path}
                  </span>
                  <span className="shrink-0 text-accent-secondary/80">
                    L{symbol.start_line}-L{symbol.end_line}
                  </span>
                </div>
              </div>
            );
          })
        )}
      </div>
    </div>
  );
}
