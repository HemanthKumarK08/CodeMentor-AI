import os
import sys
import json
import time

sys.path.insert(0, 'backend')
from app.database.session import SessionLocal
from app.models.project import Project
from app.rag.rag_service import RAGService
from app.core.config import settings

db = SessionLocal()
project = db.query(Project).filter(Project.id == "2e454516-8c27-4d22-91d6-fa905872e021").first()
if not project:
    print("Project CarRacingGame not found!")
    sys.exit(1)

rag_service = RAGService(db=db)

QUESTIONS = [
    {
        "id": 1,
        "question": "Explain this project in simple language.",
        "expected_intent": "PROJECT_OVERVIEW",
        "description": "General project explanation in simple terms",
    },
    {
        "id": 2,
        "question": "What is the main purpose of this application?",
        "expected_intent": "PROJECT_OVERVIEW",
        "description": "Main application purpose and domain goals",
    },
    {
        "id": 3,
        "question": "Which programming language and frameworks does it use?",
        "expected_intent": "PROJECT_OVERVIEW",
        "description": "Tech stack and framework identification (Java, Swing, AWT)",
    },
    {
        "id": 4,
        "question": "Where is the main entry point?",
        "expected_intent": "ENTRY_POINT",
        "description": "Main entry point file and method (src/main/Main.java)",
    },
    {
        "id": 5,
        "question": "Explain the execution flow from application startup.",
        "expected_intent": "ENTRY_POINT",
        "description": "Startup sequence from Main to GameFrame/GamePanel/GameLoop",
    },
    {
        "id": 6,
        "question": "Explain how the major components communicate.",
        "expected_intent": "COMPONENT_SPECIFIC",
        "description": "Inter-component communication (GameLoop, CollisionManager, UI)",
    },
    {
        "id": 7,
        "question": "Which files implement the core business logic?",
        "expected_intent": "COMPONENT_SPECIFIC",
        "description": "Core logic files (engine/ and model/ packages)",
    },
    {
        "id": 8,
        "question": "Explain the role of the database or persistent storage, if present.",
        "expected_intent": "COMPONENT_SPECIFIC",
        "description": "State/persistence role (desktop game with in-memory state, no DB)",
    },
]

results = []

print("================================================================================")
print("CODEMENTOR AI — WORKSTREAM 4: RAG ACCEPTANCE TEST EVALUATION")
print("Evaluating 8 mandatory questions against CarRacingGame...")
print("================================================================================\n")

for q in QUESTIONS:
    q_id = q["id"]
    q_text = q["question"]
    exp_intent = q["expected_intent"]
    print(f"[{q_id}/8] Evaluating: '{q_text}'...")

    t0 = time.time()
    pq = rag_service.query_processor.process(q_text)
    resp = rag_service.ask(project=project, question=q_text)
    latency = round(time.time() - t0, 2)

    # Retrieval inspection
    retrieved_summary = []
    source_files_set = []
    for s in resp.sources_used:
        if s.file_path not in source_files_set:
            source_files_set.append(s.file_path)
        retrieved_summary.append({
            "context_id": s.context_id,
            "file_path": s.file_path,
            "start_line": s.start_line,
            "end_line": s.end_line,
            "primary_symbol": s.primary_symbol,
            "symbol_type": s.symbol_type,
            "similarity_score": round(s.similarity_score, 4),
            "retrieval_method": s.retrieval_method,
        })

    # Citation inspection
    citations_data = []
    for c in resp.citations:
        citations_data.append({
            "citation_id": c.citation_id,
            "file_path": c.file_path,
            "start_line": c.start_line,
            "end_line": c.end_line,
            "symbol_name": c.symbol_name,
            "code_preview": c.code_preview[:120] if c.code_preview else "",
        })

    # Determine answer provider
    is_live_gemini = resp.model and "gemini" in resp.model.lower() and "fallback" not in resp.model.lower() and "demo" not in resp.model.lower()
    answered_by = f"Gemini ({resp.model})" if is_live_gemini else f"Deterministic Grounded Fallback ({resp.model})"

    # Grounding & Quality Evaluation
    is_only_code = (
        "#### " in resp.answer and
        ("```java" in resp.answer or "```" in resp.answer) and
        ("Located in `" in resp.answer) and
        len(resp.answer.split("```")) > 2
    )

    lines = [l.strip() for l in resp.answer.splitlines() if l.strip()]
    prose_lines = [l for l in lines if not l.startswith("#") and not l.startswith("```") and not l.startswith("Located in") and not l.startswith("- [Source")]
    is_understandable = (len(prose_lines) >= 1 and len(" ".join(prose_lines)) >= 60) and not is_only_code
    is_relevant = len(resp.sources_used) > 0
    is_repo_specific = "Car Racing Game" in resp.answer or "CarRacingGame" in resp.answer or "main" in resp.answer.lower() or "engine" in resp.answer.lower() or "game" in resp.answer.lower()

    # Special check for Q8 (database absence check)
    if q_id == 8:
        is_relevant = any(k in resp.answer.lower() for k in ["no database", "in-memory", "no external", "not use", "no persistent", "none"])

    # Intent accuracy
    intent_correct = (pq.query_intent == exp_intent)
    status_grade = "PASS" if (is_understandable and is_relevant and is_repo_specific and intent_correct and not is_only_code) else "FAIL"

    result_item = {
        "question_id": q_id,
        "question": q_text,
        "description": q["description"],
        "expected_intent": exp_intent,
        "detected_intent": pq.query_intent,
        "intent_correct": intent_correct,
        "retrieved_source_files": source_files_set,
        "retrieved_chunk_count": len(resp.sources_used),
        "actual_model_used": resp.model,
        "answered_by": answered_by,
        "response_latency_seconds": latency,
        "citations_count": len(resp.citations),
        "citations": citations_data,
        "grounding_evaluation": {
            "is_understandable": is_understandable,
            "is_relevant": is_relevant,
            "is_repository_specific": is_repo_specific,
            "contains_only_code_snippets": is_only_code,
            "status": status_grade,
        },
        "complete_answer": resp.answer,
    }
    results.append(result_item)
    print(f"   -> Intent: {pq.query_intent} (Expected: {exp_intent}) | Model: {resp.model}")
    print(f"   -> Answered By: {answered_by} in {latency}s")
    print(f"   -> Citations: {len(resp.citations)} | Status: {status_grade}")
    print(f"   -> Preview: {resp.answer[:140]}...\n")

out_path = "docs/assets/acceptance/rag_remediation_evidence.json"
os.makedirs(os.path.dirname(out_path), exist_ok=True)
with open(out_path, "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2)

print(f"\n[DONE] Saved RAG acceptance evaluation of {len(results)} questions to {out_path}")
