import React, { useEffect, useRef, useState, useCallback } from "react";
import mermaid from "mermaid";
import {
  ZoomIn,
  ZoomOut,
  Maximize2,
  Minimize2,
  RotateCcw,
  Download,
  Copy,
  Check,
  Search,
  Move,
  FileCode,
  Scan,
} from "lucide-react";

// Initialize mermaid with dark developer theme
mermaid.initialize({
  startOnLoad: false,
  theme: "dark",
  securityLevel: "loose",
  themeVariables: {
    darkMode: true,
    background: "#090D16",
    primaryColor: "#4F46E5",
    primaryTextColor: "#F1F5F9",
    primaryBorderColor: "#6366F1",
    lineColor: "#64748B",
    secondaryColor: "#1E293B",
    tertiaryColor: "#0F172A",
    noteBkgColor: "#1E293B",
    noteTextColor: "#F1F5F9",
    fontFamily: "ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
    fontSize: "13px",
  },
});

export function MermaidViewer({
  chart,
  diagramType,
  title,
  nodes = [],
  onNodeClick,
  onOpenSource,
}) {
  const containerRef = useRef(null);
  const svgWrapperRef = useRef(null);

  const [svgContent, setSvgContent] = useState("");
  const [renderError, setRenderError] = useState(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const [isPanning, setIsPanning] = useState(false);
  const [startPan, setStartPan] = useState({ x: 0, y: 0 });
  const [isFullscreen, setIsFullscreen] = useState(false);
  const [copiedSource, setCopiedSource] = useState(false);
  const [searchQuery, setSearchQuery] = useState("");

  // Dynamic Fit to Screen calculation
  const handleFitToScreen = useCallback(() => {
    if (!containerRef.current || !svgWrapperRef.current) return;
    const svgEl = svgWrapperRef.current.querySelector("svg");
    if (!svgEl) return;

    let svgWidth = 800;
    let svgHeight = 600;

    const viewBox = svgEl.viewBox?.baseVal;
    if (viewBox && viewBox.width > 0 && viewBox.height > 0) {
      svgWidth = viewBox.width;
      svgHeight = viewBox.height;
    } else {
      try {
        const bbox = svgEl.getBBox();
        if (bbox && bbox.width > 0 && bbox.height > 0) {
          svgWidth = bbox.width;
          svgHeight = bbox.height;
        }
      } catch (e) {
        svgWidth = svgEl.clientWidth || 800;
        svgHeight = svgEl.clientHeight || 600;
      }
    }

    const containerRect = containerRef.current.getBoundingClientRect();
    if (!containerRect || containerRect.width <= 0 || containerRect.height <= 0) return;
    const availableWidth = Math.max(containerRect.width - 48, 200);
    const availableHeight = Math.max(containerRect.height - 90, 200);

    const scaleX = availableWidth / svgWidth;
    const scaleY = availableHeight / svgHeight;
    let optimalScale = Math.min(scaleX, scaleY);

    // Clamp between 0.35 and 1.6 for readability
    optimalScale = Math.max(0.35, Math.min(optimalScale, 1.6));

    setZoom(optimalScale);
    setPan({ x: 0, y: 0 });
  }, []);

  // Render diagram on chart change
  useEffect(() => {
    let isMounted = true;
    if (!chart || !chart.trim()) {
      setSvgContent("");
      return;
    }

    const uniqueId = `mermaid_${diagramType}_${Math.random().toString(36).substr(2, 9)}`;

    try {
      const renderPromise = mermaid.render(uniqueId, chart);
      if (renderPromise && typeof renderPromise.then === "function") {
        renderPromise
          .then(({ svg }) => {
            if (!isMounted) return;
            setSvgContent(svg);
            setRenderError(null);
            setTimeout(handleFitToScreen, 50);
          })
          .catch((err) => {
            if (!isMounted) return;
            console.error("Mermaid render error:", err);
            setRenderError("Failed to render diagram syntax.");
          });
      }
    } catch (err) {
      if (!isMounted) return;
      console.error("Mermaid render error:", err);
      setRenderError("Failed to render diagram syntax.");
    }

    return () => {
      isMounted = false;
    };
  }, [chart, diagramType, handleFitToScreen]);

  // Bind interactive clicks and highlights onto SVG DOM elements
  useEffect(() => {
    if (!svgWrapperRef.current || !svgContent) return;

    const wrapper = svgWrapperRef.current;
    const svgEl = wrapper.querySelector("svg");
    if (!svgEl) return;

    // Extract valid viewBox to guarantee measurable, nonzero intrinsic geometry
    let vbWidth = svgEl.viewBox?.baseVal?.width;
    let vbHeight = svgEl.viewBox?.baseVal?.height;

    if (!vbWidth || !vbHeight || vbWidth <= 0 || vbHeight <= 0) {
      try {
        const bbox = svgEl.getBBox();
        if (bbox && bbox.width > 0 && bbox.height > 0) {
          vbWidth = bbox.width;
          vbHeight = bbox.height;
          if (!svgEl.getAttribute("viewBox")) {
            svgEl.setAttribute("viewBox", `${bbox.x} ${bbox.y} ${bbox.width} ${bbox.height}`);
          }
        }
      } catch (e) {
        vbWidth = 800;
        vbHeight = 600;
      }
    }

    // Set explicit pixel dimensions matching viewBox so SVG maintains intrinsic layout geometry
    svgEl.style.width = `${vbWidth}px`;
    svgEl.style.height = `${vbHeight}px`;
    svgEl.style.maxWidth = "none";
    svgEl.style.maxHeight = "none";
    svgEl.style.overflow = "visible";
    svgEl.style.display = "block";

    // Attach click listeners to nodes
    const nodeElements = svgEl.querySelectorAll(
      ".node, .classGroup, g[id*='flowchart-'], g[id*='classId-']"
    );

    nodeElements.forEach((el) => {
      el.style.cursor = "pointer";
      el.classList.add("transition-opacity", "hover:opacity-80");

      const handleClick = (e) => {
        e.stopPropagation();
        const rawText = el.textContent || "";
        // Match against known nodes list
        const cleanName = rawText.replace(/[\u{1F300}-\u{1F9FF}]/gu, "").trim();
        const matched = nodes.find(
          (n) =>
            cleanName.includes(n.label) ||
            n.label.includes(cleanName) ||
            el.id.includes(n.id)
        );

        if (matched && onNodeClick) {
          onNodeClick(matched);
        } else if (onNodeClick) {
          onNodeClick({ id: el.id, label: cleanName, type: "component" });
        }
      };

      el.addEventListener("click", handleClick);
    });

    // Node search highlighting
    if (searchQuery.trim()) {
      const q = searchQuery.toLowerCase();
      nodeElements.forEach((el) => {
        const text = (el.textContent || "").toLowerCase();
        if (text.includes(q)) {
          el.style.filter = "drop-shadow(0 0 8px rgba(99, 102, 241, 0.8))";
          el.style.opacity = "1";
        } else {
          el.style.filter = "none";
          el.style.opacity = "0.3";
        }
      });
    } else {
      nodeElements.forEach((el) => {
        el.style.filter = "none";
        el.style.opacity = "1";
      });
    }
  }, [svgContent, nodes, onNodeClick, searchQuery]);

  // Pan controls
  const handleMouseDown = (e) => {
    if (e.target.closest("button") || e.target.closest("input")) return;
    setIsPanning(true);
    setStartPan({ x: e.clientX - pan.x, y: e.clientY - pan.y });
  };

  const handleMouseMove = (e) => {
    if (!isPanning) return;
    setPan({ x: e.clientX - startPan.x, y: e.clientY - startPan.y });
  };

  const handleMouseUp = () => {
    setIsPanning(false);
  };

  // Zoom controls
  const handleZoomIn = () => setZoom((z) => Math.min(z + 0.2, 3));
  const handleZoomOut = () => setZoom((z) => Math.max(z - 0.2, 0.4));
  const handleResetZoom = () => {
    setZoom(1);
    setPan({ x: 0, y: 0 });
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.08 : 0.92;
    setZoom((prev) => Math.max(0.2, Math.min(prev * factor, 4.0)));
  };

  // Export SVG
  const handleExportSVG = () => {
    if (!svgContent) return;
    const blob = new Blob([svgContent], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `${diagramType || "architecture"}.svg`;
    a.click();
    URL.revokeObjectURL(url);
  };

  // Export PNG via Canvas
  const handleExportPNG = () => {
    if (!svgContent) return;
    const svgEl = svgWrapperRef.current?.querySelector("svg");
    let vbWidth = 1200;
    let vbHeight = 800;
    if (svgEl) {
      const vb = svgEl.viewBox?.baseVal;
      if (vb && vb.width > 0 && vb.height > 0) {
        vbWidth = vb.width;
        vbHeight = vb.height;
      } else {
        vbWidth = parseFloat(svgEl.style.width) || svgEl.clientWidth || 1200;
        vbHeight = parseFloat(svgEl.style.height) || svgEl.clientHeight || 800;
      }
    }

    let cleanSvg = svgContent;
    if (!cleanSvg.includes('width="') && !cleanSvg.includes("width='")) {
      cleanSvg = cleanSvg.replace("<svg", `<svg width="${vbWidth}" height="${vbHeight}"`);
    }

    const img = new Image();
    const svgBlob = new Blob([cleanSvg], { type: "image/svg+xml;charset=utf-8" });
    const url = URL.createObjectURL(svgBlob);

    img.onload = () => {
      const canvas = document.createElement("canvas");
      canvas.width = Math.max(vbWidth * 1.5, 1200);
      canvas.height = Math.max(vbHeight * 1.5, 800);
      const ctx = canvas.getContext("2d");
      ctx.fillStyle = "#090D16";
      ctx.fillRect(0, 0, canvas.width, canvas.height);
      ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

      const pngUrl = canvas.toDataURL("image/png");
      const a = document.createElement("a");
      a.href = pngUrl;
      a.download = `${diagramType || "architecture"}.png`;
      a.click();
      URL.revokeObjectURL(url);
    };
    img.src = url;
  };

  // Copy Mermaid DSL
  const handleCopySource = () => {
    navigator.clipboard.writeText(chart || "");
    setCopiedSource(true);
    setTimeout(() => setCopiedSource(false), 2000);
  };

  return (
    <div
      ref={containerRef}
      className={`relative flex flex-col bg-canvas border border-border-subtle rounded-xl overflow-hidden select-none transition-all ${
        isFullscreen ? "fixed inset-4 z-50 shadow-2xl bg-canvas" : "h-full w-full"
      }`}
    >
      {/* Top Toolbar */}
      <div className="h-11 px-3 border-b border-border-subtle/70 bg-surface/80 backdrop-blur flex items-center justify-between gap-3 shrink-0">
        <div className="flex items-center gap-2 min-w-0">
          <span className="text-xs font-semibold text-content-primary truncate">
            {title}
          </span>
          <span className="text-[10px] font-mono px-1.5 py-0.5 rounded bg-surface border border-border-subtle text-content-muted">
            {nodes.length} nodes
          </span>
        </div>

        {/* Search in diagram */}
        <div className="flex items-center gap-1.5 max-w-[200px] w-full">
          <div className="relative w-full">
            <Search className="w-3.5 h-3.5 text-content-muted absolute left-2 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Find node..."
              className="w-full bg-canvas border border-border-subtle rounded-md pl-7 pr-2 py-1 text-xs text-content-primary placeholder:text-content-muted focus:outline-none focus:border-accent-primary font-mono"
            />
          </div>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-1">
          <button
            onClick={handleZoomIn}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title="Zoom In"
          >
            <ZoomIn className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleZoomOut}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title="Zoom Out"
          >
            <ZoomOut className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleResetZoom}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover text-[11px] font-mono"
            title="Reset Zoom"
          >
            <RotateCcw className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleFitToScreen}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover flex items-center gap-1 text-[11px] font-mono"
            title="Fit to Screen"
          >
            <Scan className="w-3.5 h-3.5 text-accent-secondary" />
            <span className="hidden sm:inline">Fit</span>
          </button>

          <div className="w-px h-3.5 bg-border-subtle mx-1" />

          <button
            onClick={handleExportSVG}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title="Export as SVG"
          >
            <Download className="w-3.5 h-3.5" />
          </button>
          <button
            onClick={handleExportPNG}
            className="px-2 py-1 rounded-md text-[11px] font-mono text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title="Export as PNG"
          >
            PNG
          </button>
          <button
            onClick={handleCopySource}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title="Copy Mermaid DSL"
          >
            {copiedSource ? <Check className="w-3.5 h-3.5 text-status-success" /> : <Copy className="w-3.5 h-3.5" />}
          </button>

          <div className="w-px h-3.5 bg-border-subtle mx-1" />

          <button
            onClick={() => setIsFullscreen((prev) => !prev)}
            className="p-1.5 rounded-md text-content-muted hover:text-content-primary hover:bg-surface-hover"
            title={isFullscreen ? "Exit Fullscreen" : "Fullscreen"}
          >
            {isFullscreen ? <Minimize2 className="w-3.5 h-3.5" /> : <Maximize2 className="w-3.5 h-3.5" />}
          </button>
        </div>
      </div>

      {/* Diagram Canvas */}
      <div
        className="flex-1 overflow-hidden relative cursor-grab active:cursor-grabbing bg-canvas flex items-center justify-center p-4"
        onMouseDown={handleMouseDown}
        onMouseMove={handleMouseMove}
        onMouseUp={handleMouseUp}
        onWheel={handleWheel}
      >
        {renderError ? (
          <div className="text-center p-6 text-status-error font-mono text-xs">
            <p>{renderError}</p>
          </div>
        ) : (
          <div
            ref={svgWrapperRef}
            style={{
              transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`,
              transformOrigin: "center center",
              transition: isPanning ? "none" : "transform 0.1s ease-out",
            }}
            dangerouslySetInnerHTML={{ __html: svgContent }}
          />
        )}

        {/* Pan Helper Badge */}
        <div className="absolute bottom-2.5 left-3 pointer-events-none text-[10px] font-mono text-content-muted/60 flex items-center gap-1.5">
          <Move className="w-3 h-3" />
          <span>Click & drag to pan • Click node to inspect details</span>
        </div>
      </div>
    </div>
  );
}
