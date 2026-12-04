import uuid
from datetime import datetime
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import desc
from app.models.architecture import (
    ArchitectureAnalysis,
    ArchitectureComponent,
    ArchitectureRelationship,
    ArchitectureDiagram,
)
from app.architecture.architecture_models import (
    ArchitectureAnalysisResult,
    ComponentDetailResponse,
)


class ArchitectureRepository:
    """Handles database persistence, queries, and caching for repository architecture analysis."""

    @classmethod
    def save_analysis(
        cls,
        db: Session,
        project_id: str,
        user_id: int,
        result: ArchitectureAnalysisResult,
    ) -> ArchitectureAnalysis:
        # Check existing version
        existing = (
            db.query(ArchitectureAnalysis)
            .filter(ArchitectureAnalysis.project_id == project_id)
            .order_by(desc(ArchitectureAnalysis.analysis_version))
            .first()
        )
        version = (existing.analysis_version + 1) if existing else 1

        # Clean prior analyses for this project to maintain clean storage
        if existing:
            db.query(ArchitectureAnalysis).filter(ArchitectureAnalysis.project_id == project_id).delete()
            db.flush()

        now = datetime.utcnow()
        analysis = ArchitectureAnalysis(
            id=str(uuid.uuid4()),
            project_id=project_id,
            user_id=user_id,
            status="COMPLETED",
            analysis_version=version,
            started_at=now,
            completed_at=now,
            summary_json={
                "metrics": result.metrics.model_dump(),
                "tiers": result.tiers,
                "circular_dependencies": result.circular_dependencies,
                "entry_points": [ep.model_dump() for ep in result.entry_points],
                "application_root": getattr(result, "application_root", ""),
                "is_nested_root": getattr(result, "is_nested_root", False),
            },
        )
        db.add(analysis)
        db.flush()

        # Save components
        key_to_id: Dict[str, str] = {}
        for c in result.components:
            cid = str(uuid.uuid4())
            key_to_id[c.component_key] = cid
            comp_record = ArchitectureComponent(
                id=cid,
                analysis_id=analysis.id,
                component_key=c.component_key,
                component_name=c.component_name,
                component_type=c.component_type,
                file_path=c.file_path,
                start_line=c.start_line,
                end_line=c.end_line,
                description=c.description,
                confidence=c.confidence,
                metadata_json=c.metadata,
            )
            db.add(comp_record)
        db.flush()

        # Save relationships
        for rel in result.relationships:
            src_id = key_to_id.get(rel.source_key)
            tgt_id = key_to_id.get(rel.target_key)
            # Create synthetic target component if external library
            if not tgt_id and rel.target_key.startswith("external:"):
                tgt_id = str(uuid.uuid4())
                key_to_id[rel.target_key] = tgt_id
                ext_name = rel.target_key.replace("external:", "")
                db.add(
                    ArchitectureComponent(
                        id=tgt_id,
                        analysis_id=analysis.id,
                        component_key=rel.target_key,
                        component_name=ext_name,
                        component_type="external_library",
                        description=f"External library dependency: {ext_name}",
                        confidence=1.0,
                    )
                )
                db.flush()

            if src_id and tgt_id:
                rel_record = ArchitectureRelationship(
                    id=str(uuid.uuid4()),
                    analysis_id=analysis.id,
                    source_component_id=src_id,
                    target_component_id=tgt_id,
                    relationship_type=rel.relationship_type,
                    evidence_json=rel.evidence,
                    confidence=rel.confidence,
                )
                db.add(rel_record)

        # Save diagrams
        for diag_type, d_data in result.diagrams.items():
            diag_record = ArchitectureDiagram(
                id=str(uuid.uuid4()),
                analysis_id=analysis.id,
                diagram_type=diag_type,
                mermaid_source=d_data.mermaid_source,
                diagram_data=d_data.model_dump(),
            )
            db.add(diag_record)

        db.commit()
        db.refresh(analysis)
        return analysis

    @classmethod
    def get_latest_analysis(cls, db: Session, project_id: str) -> Optional[ArchitectureAnalysis]:
        return (
            db.query(ArchitectureAnalysis)
            .filter(ArchitectureAnalysis.project_id == project_id)
            .order_by(desc(ArchitectureAnalysis.analysis_version))
            .first()
        )

    @classmethod
    def get_diagram(cls, db: Session, analysis_id: str, diagram_type: str) -> Optional[ArchitectureDiagram]:
        return (
            db.query(ArchitectureDiagram)
            .filter(
                ArchitectureDiagram.analysis_id == analysis_id,
                ArchitectureDiagram.diagram_type == diagram_type,
            )
            .first()
        )

    @classmethod
    def get_components(
        cls, db: Session, analysis_id: str, component_type: Optional[str] = None
    ) -> List[ArchitectureComponent]:
        q = db.query(ArchitectureComponent).filter(ArchitectureComponent.analysis_id == analysis_id)
        if component_type:
            q = q.filter(ArchitectureComponent.component_type == component_type)
        return q.all()

    @classmethod
    def get_component_detail(
        cls, db: Session, analysis_id: str, component_id_or_key: str
    ) -> Optional[ComponentDetailResponse]:
        comp = (
            db.query(ArchitectureComponent)
            .filter(
                ArchitectureComponent.analysis_id == analysis_id,
                (ArchitectureComponent.id == component_id_or_key)
                | (ArchitectureComponent.component_key == component_id_or_key),
            )
            .first()
        )
        if not comp:
            return None

        # Fetch incoming & outgoing relationships
        incoming_rels = (
            db.query(ArchitectureRelationship)
            .filter(
                ArchitectureRelationship.analysis_id == analysis_id,
                ArchitectureRelationship.target_component_id == comp.id,
            )
            .all()
        )
        outgoing_rels = (
            db.query(ArchitectureRelationship)
            .filter(
                ArchitectureRelationship.analysis_id == analysis_id,
                ArchitectureRelationship.source_component_id == comp.id,
            )
            .all()
        )

        in_deps: List[Dict[str, Any]] = []
        for r in incoming_rels:
            src = db.query(ArchitectureComponent).filter(ArchitectureComponent.id == r.source_component_id).first()
            if src:
                in_deps.append(
                    {
                        "component_name": src.component_name,
                        "component_type": src.component_type,
                        "relationship_type": r.relationship_type,
                        "file_path": src.file_path,
                        "evidence": r.evidence_json,
                    }
                )

        out_deps: List[Dict[str, Any]] = []
        source_evidence: List[Dict[str, Any]] = []
        for r in outgoing_rels:
            tgt = db.query(ArchitectureComponent).filter(ArchitectureComponent.id == r.target_component_id).first()
            if tgt:
                out_deps.append(
                    {
                        "component_name": tgt.component_name,
                        "component_type": tgt.component_type,
                        "relationship_type": r.relationship_type,
                        "file_path": tgt.file_path,
                        "evidence": r.evidence_json,
                    }
                )
            if r.evidence_json:
                source_evidence.append(r.evidence_json)

        return ComponentDetailResponse(
            id=comp.id,
            component_key=comp.component_key,
            component_name=comp.component_name,
            component_type=comp.component_type,
            file_path=comp.file_path,
            start_line=comp.start_line,
            end_line=comp.end_line,
            description=comp.description,
            confidence=comp.confidence,
            metadata=comp.metadata_json or {},
            incoming_dependencies=in_deps,
            outgoing_dependencies=out_deps,
            source_evidence=source_evidence,
        )

    @classmethod
    def delete_analysis(cls, db: Session, project_id: str) -> bool:
        deleted = (
            db.query(ArchitectureAnalysis)
            .filter(ArchitectureAnalysis.project_id == project_id)
            .delete()
        )
        db.commit()
        return bool(deleted)
