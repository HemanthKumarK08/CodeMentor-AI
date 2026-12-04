import os
import json
import requests
import sys

BASE_URL = "http://127.0.0.1:8000/api/v1"
PROJECT_ID = "2e454516-8c27-4d22-91d6-fa905872e021"

def load_credentials():
    creds_file = "backend/.demo_credentials.env"
    email = None
    password = None
    if os.path.exists(creds_file):
        with open(creds_file, "r") as f:
            for line in f:
                line = line.strip()
                if line.startswith("DEMO_USER_EMAIL="):
                    email = line.split("=", 1)[1]
                elif line.startswith("DEMO_USER_PASSWORD="):
                    password = line.split("=", 1)[1]
    return email, password

def get_auth_token(email, password):
    resp = requests.post(f"{BASE_URL}/auth/login", json={"email": email, "password": password})
    if resp.status_code != 200:
        raise RuntimeError(f"Login failed: {resp.status_code} {resp.text}")
    return resp.json()["access_token"]

def main():
    email, password = load_credentials()
    if not email or not password:
        print("Missing credentials in backend/.demo_credentials.env")
        sys.exit(1)
        
    token = get_auth_token(email, password)
    headers = {"Authorization": f"Bearer {token}"}
    
    # Create or get conversation
    resp = requests.get(f"{BASE_URL}/projects/{PROJECT_ID}/conversations", headers=headers)
    convs = resp.json() if resp.status_code == 200 else []
    
    # Create a fresh conversation for this acceptance evaluation
    create_resp = requests.post(
        f"{BASE_URL}/projects/{PROJECT_ID}/conversations",
        headers=headers,
        json={"title": "Natural Language Quality Acceptance Run"}
    )
    if create_resp.status_code != 201:
        raise RuntimeError(f"Failed to create conversation: {create_resp.status_code} {create_resp.text}")
    conv_id = create_resp.json()["id"]
    print(f"Created acceptance evaluation conversation: {conv_id}")
    
    questions = [
        "Explain this project.",
        "Explain the features of this project.",
        "Which programming languages and frameworks are used?",
        "Explain the role of GamePanel.java.",
        "How does collision detection work?",
        "Explain the application startup flow.",
        "What is the purpose of GameLoop?",
        "Does this project use a database?"
    ]
    
    evaluation_results = []
    
    for i, q in enumerate(questions, 1):
        print(f"\n[{i}/{len(questions)}] Asking: '{q}' ...")
        msg_resp = requests.post(
            f"{BASE_URL}/conversations/{conv_id}/messages",
            headers=headers,
            json={"content": q}
        )
        if msg_resp.status_code != 200:
            print(f"Error {msg_resp.status_code}: {msg_resp.text}")
            evaluation_results.append({
                "index": i,
                "question": q,
                "status": "error",
                "status_code": msg_resp.status_code,
                "error": msg_resp.text
            })
            continue
            
        data = msg_resp.json()
        content = data.get("content", "")
        model = data.get("model", "unknown")
        citations = data.get("citations", [])
        
        # Quality metrics
        starts_with_disclaimer = any(d in content[:120].lower() for d in [
            "based on the provided repository evidence",
            "i have reviewed the code",
            "based on the retrieved documents"
        ])
        contains_raw_code_dump = "#### 2. Verified Components" in content or "Defines symbol" in content
        has_citations = len(citations) > 0 or "[Source" in content
        
        print(f"Model: {model}")
        print(f"Citations count: {len(citations)}")
        print(f"Answer Preview (first 250 chars):\n{content[:250]}...")
        
        evaluation_results.append({
            "index": i,
            "question": q,
            "status": "success",
            "model": model,
            "citations_count": len(citations),
            "citations": citations,
            "starts_with_disclaimer": starts_with_disclaimer,
            "contains_raw_code_dump": contains_raw_code_dump,
            "content": content
        })
        
    out_path = "docs/assets/acceptance/chat_natural_language_evidence.json"
    with open(out_path, "w") as f:
        json.dump({
            "project_id": PROJECT_ID,
            "conversation_id": conv_id,
            "timestamp": "2026-11-28T16:25:00+05:30",
            "results": evaluation_results
        }, f, indent=2)
        
    print(f"\nEvaluation complete! Results saved to {out_path}")

if __name__ == "__main__":
    main()
