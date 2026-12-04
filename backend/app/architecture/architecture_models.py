from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class ComponentData(BaseModel):
    component_key: str
    component_name: str
    component_type: str  # module, package, class, interface, method, function, endpoint, database_table
    file_path: Optional[str] = None
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    description: Optional[str] = None
    confidence: float = 1.0
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RelationshipData(BaseModel):
    source_key: str
    target_key: str
    relationship_type: str  # imports, extends, implements, contains, calls, routes_to, references, reads_from, writes_to
    evidence: Dict[str, Any] = Field(default_factory=dict)
    confidence: float = 1.0


class DiagramNode(BaseModel):
    id: str
    label: str
    type: str
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    metadata: Dict[str, Any] = Field(default_factory=dict)


class DiagramEdge(BaseModel):
    source: str
    target: str
    label: Optional[str] = None
    type: str = "dependency"


class DiagramData(BaseModel):
    diagram_type: str
    title: str
    supported: bool = True
    mermaid_source: str = ""
    node_count: int = 0
    edge_count: int = 0
    nodes: List[DiagramNode] = Field(default_factory=list)
    edges: List[DiagramEdge] = Field(default_factory=list)
    reason_unsupported: Optional[str] = None


class ArchitectureMetrics(BaseModel):
    total_modules: int = 0
    total_components: int = 0
    total_relationships: int = 0
    total_classes: int = 0
    total_functions: int = 0
    total_api_routes: int = 0
    total_database_tables: int = 0
    circular_dependencies_count: int = 0
    unresolved_dependencies_count: int = 0
    entry_points_count: int = 0


class ArchitectureAnalysisResult(BaseModel):
    project_id: str
    status: str
    metrics: ArchitectureMetrics
    components: List[ComponentData] = Field(default_factory=list)
    relationships: List[RelationshipData] = Field(default_factory=list)
    diagrams: Dict[str, DiagramData] = Field(default_factory=dict)
    circular_dependencies: List[List[str]] = Field(default_factory=list)
    entry_points: List[ComponentData] = Field(default_factory=list)
    tiers: Dict[str, List[str]] = Field(default_factory=dict)
    application_root: str = ""
    is_nested_root: bool = False


class ComponentDetailResponse(BaseModel):
    id: str
    component_key: str
    component_name: str
    component_type: str
    file_path: Optional[str] = None
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    description: Optional[str] = None
    confidence: float
    metadata: Dict[str, Any] = Field(default_factory=dict)
    incoming_dependencies: List[Dict[str, Any]] = Field(default_factory=list)
    outgoing_dependencies: List[Dict[str, Any]] = Field(default_factory=list)
    source_evidence: List[Dict[str, Any]] = Field(default_factory=list)


class ExplainRequest(BaseModel):
    query: Optional[str] = "Explain the overall architecture of this application."
    component_key: Optional[str] = None
    diagram_type: Optional[str] = None


class CitationItem(BaseModel):
    file_path: str
    start_line: Optional[int] = None
    end_line: Optional[int] = None
    symbol_name: Optional[str] = None


class ExplainResponse(BaseModel):
    summary: str
    components_involved: List[str] = Field(default_factory=list)
    explanation: str
    citations: List[CitationItem] = Field(default_factory=list)
    confidence: float = 0.95
    limitations: Optional[str] = None
