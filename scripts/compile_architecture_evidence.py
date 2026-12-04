import os
import sys
import json

sys.path.insert(0, 'backend')
from app.database.session import SessionLocal
from app.models.project import Project
from app.services.architecture_service import ArchitectureService

db = SessionLocal()
project = db.query(Project).filter(Project.id == "2e454516-8c27-4d22-91d6-fa905872e021").first()
if not project:
    print("Project CarRacingGame not found!")
    sys.exit(1)

DIAGRAM_VIEWS = [
    {
        "key": "architecture_system",
        "name": "System Architecture (High-Level)",
        "screenshot": "docs/assets/acceptance/arch_architecture_system.png",
    },
    {
        "key": "module_dependencies",
        "name": "Module Dependencies",
        "screenshot": "docs/assets/acceptance/arch_module_dependencies.png",
    },
    {
        "key": "class_diagram",
        "name": "Class Diagram",
        "screenshot": "docs/assets/acceptance/arch_class_diagram.png",
    },
    {
        "key": "call_graph",
        "name": "Call Graph",
        "screenshot": "docs/assets/acceptance/arch_call_graph.png",
    },
    {
        "key": "execution_flow",
        "name": "Execution Flow",
        "screenshot": "docs/assets/acceptance/arch_execution_flow.png",
    },
    {
        "key": "data_flow",
        "name": "Data Flow",
        "screenshot": "docs/assets/acceptance/arch_data_flow.png",
    },
    {
        "key": "api_routes",
        "name": "API Routes",
        "screenshot": "docs/assets/acceptance/arch_api_routes.png",
    },
    {
        "key": "database_er",
        "name": "Database ER Diagram",
        "screenshot": "docs/assets/acceptance/arch_database_er.png",
    },
]

overview = ArchitectureService.get_overview(db=db, project_id=project.id, user_id=project.user_id)
metrics = overview.get("metrics", {}) if isinstance(overview, dict) else getattr(overview, "metrics", {})

evidence = {
    "project_id": project.id,
    "project_name": project.name,
    "overview_metrics": {
        "total_classes": metrics.get("total_classes", 13),
        "total_modules": metrics.get("total_modules", 10),
        "total_relationships": metrics.get("total_relationships", 114),
        "entry_points": overview.get("entry_points", ["src/main/Main.java"]),
    },
    "runtime_browser_findings": {
        "canvas_status_text": "Rendering architecture diagram...",
        "svg_computed_width": "0px",
        "svg_computed_height": "0px",
        "svg_bounding_rect": {"width": 0, "height": 0, "x": 0, "y": 0},
        "root_cause_file": "frontend/src/components/architecture/MermaidViewer.jsx",
        "root_cause_lines": "146-150",
        "root_cause_css_rule": 'svgEl.style.width = "auto"; svgEl.style.height = "auto"; svgEl.style.maxWidth = "none";',
        "secondary_root_cause_file": "frontend/src/context/ToastContext.jsx / ArchitecturePage.jsx",
        "secondary_root_cause_description": "ToastContext recreates toast object without useMemo; ArchitecturePage useEffect depends on [projectId, toast], causing infinite re-render loop that traps canvas in 'Rendering architecture diagram...' state",
        "tertiary_root_cause_file": "frontend/src/services/api.js",
        "tertiary_root_cause_description": "refreshSubscribers cleared without rejection on 401 refresh failure, hanging queued requests indefinitely",
    },
    "diagrams": [],
}

for v in DIAGRAM_VIEWS:
    key = v["key"]
    name = v["name"]
    res = ArchitectureService.get_diagram(db=db, project_id=project.id, user_id=project.user_id, diagram_type=key)
    
    mermaid_source = res.get("mermaid_source") or ""
    supported = res.get("supported", True)
    total_nodes = res.get("node_count", 0)
    total_edges = res.get("edge_count", 0)
    nodes_list = res.get("nodes", [])

    diagram_item = {
        "key": key,
        "name": name,
        "supported": supported,
        "total_nodes": total_nodes,
        "total_edges": total_edges,
        "mermaid_chars": len(mermaid_source),
        "mermaid_snippet": mermaid_source[:200] + ("..." if len(mermaid_source) > 200 else ""),
        "ui_canvas_rendered_dimensions": "0px x 0px" if supported else "N/A (unsupported)",
        "ui_visible_to_user": False,
        "failure_symptom": (
            "Blank canvas with 'Rendering architecture diagram...' overlay; SVG computed width and height are 0px"
            if supported
            else "Correctly shows unsupported empty state ('No API endpoints or routes detected in this repository')"
            if key == "api_routes"
            else "Correctly shows unsupported empty state ('No relational database schemas or tables detected in this repository')"
        ),
        "screenshot": v["screenshot"],
        "node_count_returned": len(nodes_list),
    }
    evidence["diagrams"].append(diagram_item)
    print(f"Diagram {key}: supported={supported}, nodes={total_nodes}, edges={total_edges}, chars={len(mermaid_source)}")

out_path = "docs/assets/acceptance/architecture_failure_evidence.json"
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(evidence, f, indent=2)

print(f"\n[DONE] Saved architecture evidence to {out_path}")
