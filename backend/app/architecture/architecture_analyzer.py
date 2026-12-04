from typing import List, Dict, Any
from app.architecture.architecture_models import (
    ArchitectureAnalysisResult,
    ArchitectureMetrics,
    ComponentData,
    RelationshipData,
)
from app.architecture.module_detector import ModuleDetector
from app.architecture.dependency_analyzer import DependencyAnalyzer
from app.architecture.class_relationship_analyzer import ClassRelationshipAnalyzer
from app.architecture.call_graph_analyzer import CallGraphAnalyzer
from app.architecture.data_flow_analyzer import DataFlowAnalyzer
from app.architecture.route_analyzer import RouteAnalyzer
from app.architecture.database_analyzer import DatabaseAnalyzer
from app.architecture.diagram_generator import DiagramGenerator
from app.architecture.root_resolver import RootResolver


class ArchitectureAnalyzer:
    """Orchestrates multi-phase static architecture analysis across an imported repository."""

    @classmethod
    def analyze_repository(
        cls,
        project_id: str,
        files: List[Any],
        root_path: str,
        symbols: List[Any],
    ) -> ArchitectureAnalysisResult:
        # 0. Application Root Resolution
        root_info = RootResolver.resolve_application_root(files, root_path)
        rel_root = root_info.relative_root

        # 1. Module & Package Detection
        modules = ModuleDetector.detect_modules(files, root_path, relative_root=rel_root)

        # 2. Dependency Analysis (NetworkX Graph)
        module_relationships, circular_deps, dep_metrics = DependencyAnalyzer.analyze_dependencies(
            files, root_path, modules, relative_root=rel_root
        )

        # 3. Class Relationships
        classes, class_relationships = ClassRelationshipAnalyzer.analyze_classes(
            files, root_path, symbols
        )

        # 4. Function Call Graph & Entry Points
        callable_comps, call_relationships, entry_points = CallGraphAnalyzer.analyze_call_graph(
            files, root_path, symbols
        )

        # 5. Database Analysis
        tables, table_relationships = DatabaseAnalyzer.analyze_database(
            files, root_path, symbols, relative_root=rel_root
        )

        # 6. Data Flow
        data_flow_relationships = DataFlowAnalyzer.analyze_data_flow(
            modules, classes, call_relationships, files, root_path, database_components=tables
        )

        # 7. API Route Analysis
        routes, route_relationships = RouteAnalyzer.analyze_routes(files, root_path)

        # Aggregate all components & relationships
        all_components: List[ComponentData] = []
        all_components.extend(modules)
        all_components.extend(classes)
        all_components.extend(callable_comps)
        all_components.extend(routes)
        all_components.extend(tables)

        all_relationships: List[RelationshipData] = []
        all_relationships.extend(module_relationships)
        all_relationships.extend(class_relationships)
        all_relationships.extend(call_relationships)
        all_relationships.extend(data_flow_relationships)
        all_relationships.extend(route_relationships)
        all_relationships.extend(table_relationships)

        # 8. Generate Diagrams
        diagrams = DiagramGenerator.generate_all_diagrams(
            modules=modules,
            classes=classes,
            call_components=callable_comps,
            entry_points=entry_points,
            module_relationships=module_relationships,
            class_relationships=class_relationships,
            call_relationships=call_relationships,
            data_flow_relationships=data_flow_relationships,
            route_components=routes,
            database_components=tables,
            database_relationships=table_relationships,
        )

        # Tier breakdown
        tiers: Dict[str, List[str]] = {}
        for m in modules:
            t = m.metadata.get("tier", "general")
            tiers.setdefault(t, []).append(m.component_name)

        metrics = ArchitectureMetrics(
            total_modules=len(modules),
            total_components=len(all_components),
            total_relationships=len(all_relationships),
            total_classes=len(classes),
            total_functions=len(callable_comps),
            total_api_routes=len(routes),
            total_database_tables=len(tables),
            circular_dependencies_count=dep_metrics.get("circular_dependencies_count", 0),
            unresolved_dependencies_count=dep_metrics.get("unresolved_dependencies_count", 0),
            entry_points_count=len(entry_points),
        )

        return ArchitectureAnalysisResult(
            project_id=project_id,
            status="COMPLETED",
            metrics=metrics,
            components=all_components,
            relationships=all_relationships,
            diagrams=diagrams,
            circular_dependencies=circular_deps,
            entry_points=entry_points,
            tiers=tiers,
            application_root=rel_root,
            is_nested_root=root_info.is_nested,
        )
