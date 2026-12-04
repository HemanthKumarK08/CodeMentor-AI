import os
import sys
import json
import time

sys.path.insert(0, 'backend')
from app.database.session import SessionLocal
from app.models.project import Project
from app.models.repository_file import RepositoryFile
from app.rag.rag_service import RAGService
from app.ai.gemini_client import GeminiClient

print('=== SECTION 3 & 4: AI, RAG & CITATION VALIDATION ===\n')

db = SessionLocal()

# Target Projects
p_car = db.query(Project).filter(Project.id == '2e454516-8c27-4d22-91d6-fa905872e021').first()
p_cloud = db.query(Project).filter(Project.id == '7538f5e3-eb93-4c73-a7ae-25839b0e4306').first()

# 15 Evaluation Questions
EVAL_QUESTIONS = [
    # CarRacingGame (Java Desktop)
    {
        'id': 1,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'Explain this project',
        'intent': 'PROJECT_OVERVIEW',
        'expected_topics': ['racing', 'game', 'ui', 'engine', 'loop', 'model', 'car']
    },
    {
        'id': 2,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'What does this application do?',
        'intent': 'PROJECT_OVERVIEW',
        'expected_topics': ['player', 'obstacle', 'racing', 'game', 'controls', 'speed']
    },
    {
        'id': 3,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'Where is the entry point?',
        'intent': 'ENTRY_POINT',
        'expected_topics': ['Main.java', 'main', 'Main.main']
    },
    {
        'id': 4,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'How is the user interface structured?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['GameFrame', 'GamePanel', 'MenuPanel']
    },
    {
        'id': 5,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'How does the game loop update the game state?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['GameLoop', 'update', 'loop', 'run']
    },
    {
        'id': 6,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'How does collision detection work?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['CollisionManager', 'hasCollision', 'player', 'obstacle']
    },
    {
        'id': 7,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'How is difficulty managed?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['DifficultyManager', 'speed', 'difficulty']
    },
    {
        'id': 8,
        'project': p_car,
        'repo_name': 'CarRacingGame',
        'question': 'What is the role of PlayerCar and Obstacle?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['PlayerCar', 'Obstacle', 'model', 'car']
    },
    # cloud-commerce-core (Polyglot)
    {
        'id': 9,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'Explain this project',
        'intent': 'PROJECT_OVERVIEW',
        'expected_topics': ['commerce', 'cloud', 'order', 'architecture']
    },
    {
        'id': 10,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'What Python services exist in this repository?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['server.py', 'fastapi', 'service', 'python']
    },
    {
        'id': 11,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'What database tables or schemas are defined?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['schema.sql', 'table', 'users', 'orders']
    },
    {
        'id': 12,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'Where are API routes configured?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['server.py', 'route', 'app', 'fastapi']
    },
    {
        'id': 13,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'Are there any Java components in this repository?',
        'intent': 'COMPONENT_SPECIFIC',
        'expected_topics': ['PaymentGateway.java', 'PaymentGateway', 'java']
    },
    {
        'id': 14,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'What is the tech stack of this repository?',
        'intent': 'GENERAL',
        'expected_topics': ['python', 'typescript', 'java', 'sql']
    },
    {
        'id': 15,
        'project': p_cloud,
        'repo_name': 'cloud-commerce-core',
        'question': 'Where does this application start?',
        'intent': 'ENTRY_POINT',
        'expected_topics': ['server.py', 'main', 'uvicorn', 'app']
    },
]

rag_service = RAGService(db=db)

results_summary = []

for item in EVAL_QUESTIONS:
    q_id = item['id']
    proj = item['project']
    repo = item['repo_name']
    q_text = item['question']
    expected_intent = item['intent']
    expected_topics = item['expected_topics']

    print(f'Evaluating Q{q_id} ({repo}): "{q_text}"')
    t0 = time.time()
    resp = rag_service.ask(proj, q_text)
    latency = round(time.time() - t0, 2)

    # Classify provider
    is_gemini = resp.model and 'gemini' in resp.model.lower() and 'demo' not in resp.model.lower()
    provider_used = resp.model
    gemini_succeeded = is_gemini

    # Check query intent classification
    pq = rag_service.query_processor.process(q_text)
    intent_match = (pq.query_intent == expected_intent) or (expected_intent == 'GENERAL' and pq.query_intent in ('GENERAL', 'COMPONENT_SPECIFIC'))

    # Check topic coverage
    topics_found = [t for t in expected_topics if t.lower() in resp.answer.lower()]
    addresses_question = len(topics_found) >= 1

    # Citation Grounding Verification
    citations_data = []
    all_citations_valid = len(resp.citations) > 0

    for cit in resp.citations:
        rel_path = cit.file_path
        full_disk_path = os.path.join(proj.local_path, rel_path)
        file_exists = os.path.isfile(full_disk_path)

        line_range_valid = False
        actual_lines_snippet = ''
        if file_exists:
            try:
                with open(full_disk_path, 'r', encoding='utf-8', errors='replace') as f:
                    all_lines = f.readlines()
                total_lines = len(all_lines)
                if 1 <= cit.start_line <= total_lines and cit.end_line >= cit.start_line:
                    line_range_valid = True
                    actual_lines_snippet = ''.join(all_lines[cit.start_line - 1 : min(total_lines, cit.end_line)])[:150]
            except Exception:
                pass

        if not file_exists or not line_range_valid:
            all_citations_valid = False

        citations_data.append({
            'citation_id': cit.citation_id,
            'file_path': cit.file_path,
            'start_line': cit.start_line,
            'end_line': cit.end_line,
            'symbol_name': cit.symbol_name,
            'file_exists': file_exists,
            'line_range_valid': line_range_valid,
            'code_preview': cit.code_preview[:100].replace('\n', ' ')
        })

    eval_record = {
        'question_id': q_id,
        'repository': repo,
        'question': q_text,
        'classified_intent': pq.query_intent,
        'expected_intent': expected_intent,
        'intent_match': intent_match,
        'provider_used': provider_used,
        'gemini_succeeded': gemini_succeeded,
        'latency_seconds': latency,
        'addresses_question': addresses_question,
        'topics_matched': topics_found,
        'citations_count': len(resp.citations),
        'all_citations_valid': all_citations_valid,
        'citations': citations_data,
        'answer_snippet': resp.answer[:300].replace('\n', ' '),
        'full_answer': resp.answer
    }
    results_summary.append(eval_record)

    prov_status = f'Gemini ({provider_used})' if gemini_succeeded else f'Fallback ({provider_used})'
    cit_status = f'{len(resp.citations)} citations (VALID)' if all_citations_valid else f'{len(resp.citations)} citations (INVALID)'
    print(f'  -> Provider: {prov_status} | Intent: {pq.query_intent} | Latency: {latency}s | {cit_status}')

# Write detailed evaluation JSON report
output_json = 'docs/assets/acceptance/evaluation_15_questions.json'
with open(output_json, 'w') as f:
    json.dump(results_summary, f, indent=2)

print(f'\n[+] Full evaluation records written to {output_json}')

# Summary Statistics
gemini_count = sum(1 for r in results_summary if r['gemini_succeeded'])
fallback_count = sum(1 for r in results_summary if not r['gemini_succeeded'])
valid_cit_count = sum(1 for r in results_summary if r['all_citations_valid'])
addressed_count = sum(1 for r in results_summary if r['addresses_question'])

print(f'\n=== EVALUATION SUMMARY ===')
print(f'Total Questions: 15')
print(f'Gemini Live Successes: {gemini_count}/15')
print(f'Deterministic Fallback Invocations: {fallback_count}/15')
print(f'Questions with 100% Valid Citations: {valid_cit_count}/15')
print(f'Questions Successfully Addressed: {addressed_count}/15')

db.close()
