import React, { useState, useMemo } from "react";
import {
  Folder,
  FolderOpen,
  FileCode2,
  Database,
  FileText,
  Search,
  ChevronRight,
  ChevronDown,
} from "lucide-react";

// Get appropriate icon and color based on language or extension
function getFileIcon(fileName = "", language = "") {
  const ext = fileName.split(".").pop()?.toLowerCase();
  const lang = (language || "").toLowerCase();

  if (lang === "python" || ext === "py") {
    return { icon: FileCode2, color: "text-amber-400" };
  }
  if (lang === "typescript" || ext === "ts" || ext === "tsx") {
    return { icon: FileCode2, color: "text-sky-400" };
  }
  if (lang === "javascript" || ext === "js" || ext === "jsx") {
    return { icon: FileCode2, color: "text-yellow-400" };
  }
  if (lang === "java" || ext === "java") {
    return { icon: FileCode2, color: "text-orange-400" };
  }
  if (lang === "sql" || ext === "sql") {
    return { icon: Database, color: "text-emerald-400" };
  }
  if (ext === "md" || ext === "txt") {
    return { icon: FileText, color: "text-content-secondary" };
  }
  return { icon: FileCode2, color: "text-content-muted" };
}

function TreeNode({
  node,
  selectedPath,
  onSelectFile,
  expandedFolders,
  toggleFolder,
  depth = 0,
}) {
  const isDirectory = node.type === "directory";
  const isExpanded = expandedFolders[node.path] ?? depth < 2; // Auto-expand first 2 levels
  const isSelected = selectedPath === node.path;

  if (isDirectory) {
    return (
      <div>
        <div
          onClick={() => toggleFolder(node.path)}
          style={{ paddingLeft: `${depth * 14 + 10}px` }}
          className="flex items-center gap-1.5 py-1.5 pr-2 rounded text-xs font-medium text-content-secondary hover:text-content-primary hover:bg-surface-hover/80 cursor-pointer select-none transition-colors"
        >
          {isExpanded ? (
            <ChevronDown className="w-3.5 h-3.5 text-content-muted shrink-0" />
          ) : (
            <ChevronRight className="w-3.5 h-3.5 text-content-muted shrink-0" />
          )}
          {isExpanded ? (
            <FolderOpen className="w-3.5 h-3.5 text-accent-secondary shrink-0" />
          ) : (
            <Folder className="w-3.5 h-3.5 text-content-muted shrink-0" />
          )}
          <span className="truncate">{node.name}</span>
        </div>
        {isExpanded && node.children && (
          <div>
            {node.children.map((child, idx) => (
              <TreeNode
                key={child.path || idx}
                node={child}
                selectedPath={selectedPath}
                onSelectFile={onSelectFile}
                expandedFolders={expandedFolders}
                toggleFolder={toggleFolder}
                depth={depth + 1}
              />
            ))}
          </div>
        )}
      </div>
    );
  }

  const { icon: FileIcon, color: iconColor } = getFileIcon(node.name, node.language);

  return (
    <div
      onClick={() => onSelectFile(node)}
      style={{ paddingLeft: `${depth * 14 + 22}px` }}
      className={`flex items-center justify-between py-1.5 pr-2 rounded text-xs cursor-pointer select-none transition-colors group ${
        isSelected
          ? "bg-accent-primary/20 text-accent-primary border-l-2 border-accent-primary font-medium"
          : "text-content-secondary hover:text-content-primary hover:bg-surface-hover/60"
      }`}
    >
      <div className="flex items-center gap-2 truncate">
        <FileIcon className={`w-3.5 h-3.5 shrink-0 ${iconColor}`} />
        <span className="truncate">{node.name}</span>
      </div>
      {node.line_count ? (
        <span className="text-[10px] font-mono text-content-muted opacity-0 group-hover:opacity-100 transition-opacity">
          {node.line_count}L
        </span>
      ) : null}
    </div>
  );
}

export function FileTree({
  treeData,
  tree,
  selectedPath,
  onSelectFile,
  className = "",
}) {
  const effectiveTree = treeData || tree || [];
  const [searchQuery, setSearchQuery] = useState("");
  const [expandedFolders, setExpandedFolders] = useState({});

  const toggleFolder = (path) => {
    setExpandedFolders((prev) => ({
      ...prev,
      [path]: !(prev[path] ?? true),
    }));
  };

  // Filter tree recursively if search query is provided
  const items = useMemo(() => {
    const list = Array.isArray(effectiveTree)
      ? effectiveTree
      : effectiveTree?.children || [];

    if (!searchQuery.trim()) return list;

    const query = searchQuery.toLowerCase().trim();

    function filterNode(node) {
      if (node.type === "file") {
        return node.name.toLowerCase().includes(query) || node.path.toLowerCase().includes(query)
          ? node
          : null;
      }
      if (node.children) {
        const filteredChildren = node.children
          .map(filterNode)
          .filter(Boolean);
        if (filteredChildren.length > 0 || node.name.toLowerCase().includes(query)) {
          return { ...node, children: filteredChildren };
        }
      }
      return null;
    }

    return list.map(filterNode).filter(Boolean);
  }, [effectiveTree, searchQuery]);

  return (
    <div className={`flex flex-col h-full bg-sidebar border-r border-border-subtle ${className}`}>
      {/* File Tree Search Header */}
      <div className="p-3 border-b border-border-subtle">
        <div className="relative flex items-center">
          <Search className="w-3.5 h-3.5 absolute left-2.5 text-content-muted pointer-events-none" />
          <input
            type="text"
            placeholder="Filter files..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full bg-surface border border-border-subtle rounded-md pl-8 pr-3 py-1.5 text-xs text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary focus:ring-1 focus:ring-accent-primary/30"
          />
        </div>
      </div>

      {/* Tree Content */}
      <div className="flex-1 overflow-y-auto p-2 space-y-0.5">
        {items && items.length > 0 ? (
          items.map((child, idx) => (
            <TreeNode
              key={child.path || idx}
              node={child}
              selectedPath={selectedPath}
              onSelectFile={onSelectFile}
              expandedFolders={expandedFolders}
              toggleFolder={toggleFolder}
              depth={0}
            />
          ))
        ) : (
          <div className="p-4 text-center text-xs text-content-muted">
            {searchQuery ? "No matching files" : "Empty repository"}
          </div>
        )}
      </div>
    </div>
  );
}
