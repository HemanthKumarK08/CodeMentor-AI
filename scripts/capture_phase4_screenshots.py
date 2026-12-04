import asyncio
import base64
import json
import os
import subprocess
import sys
import time
import urllib.request
import zipfile
import io
import websockets
import httpx

BACKEND_URL = "http://127.0.0.1:8000/api/v1"
FRONTEND_URL = "http://127.0.0.1:5173"
SCREENSHOTS_DIR = os.path.abspath("docs/screenshots")
os.makedirs(SCREENSHOTS_DIR, exist_ok=True)
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

async def send_cdp(ws, method, params=None, req_id=1):
    msg = {"id": req_id, "method": method, "params": params or {}}
    await ws.send(json.dumps(msg))
    while True:
        resp = await ws.recv()
        data = json.loads(resp)
        if data.get("id") == req_id:
            return data

async def evaluate(ws, expr, req_id=100):
    res = await send_cdp(ws, "Runtime.evaluate", {"expression": expr, "returnByValue": True, "awaitPromise": True}, req_id)
    return res.get("result", {}).get("result", {}).get("value")

async def capture_screenshot(ws, output_path, req_id=200):
    res = await send_cdp(ws, "Page.captureScreenshot", {"format": "png", "quality": 100}, req_id)
    data = res.get("result", {}).get("data")
    if data:
        img_bytes = base64.b64decode(data)
        with open(output_path, "wb") as f:
            f.write(img_bytes)
        print(f"Captured screenshot: {output_path} ({len(img_bytes)} bytes)")
    else:
        print(f"Failed to capture screenshot: {res}")

async def main():
    print("Preparing test user and indexed project for Phase 4 screenshots...")
    timestamp = int(time.time())
    test_user = {
        "email": f"phase4_architect_{timestamp}@codementor.ai",
        "password": "Password#2026!Phase4",
        "full_name": "Antigravity RAG Architect",
    }

    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=30.0) as client:
        # Register user
        reg_resp = await client.post("/api/v1/auth/register", json=test_user)
        print(f"Register status: {reg_resp.status_code}")
        
        # Login user
        login_resp = await client.post("/api/v1/auth/login", json={"email": test_user["email"], "password": test_user["password"]})
        login_data = login_resp.json()
        access_token = login_data["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}
        
        # Create multi-language ZIP archive
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "enterprise_platform/src/authService.ts",
                'export interface UserProfile {\n'
                '  id: string;\n'
                '  email: string;\n'
                '  role: "admin" | "developer";\n'
                '}\n\n'
                'export class TokenAuthenticator {\n'
                '  private secretKey: string;\n\n'
                '  constructor(secret: string) {\n'
                '    this.secretKey = secret;\n'
                '  }\n\n'
                '  public verifyToken(token: string): boolean {\n'
                '    return token.startsWith("ey") && token.length > 25;\n'
                '  }\n'
                '}\n'
            )
            zf.writestr(
                "enterprise_platform/server.py",
                'from fastapi import FastAPI, Depends\n\n'
                'app = FastAPI(title="Enterprise Platform API")\n\n'
                '@app.get("/health")\n'
                'def health_check():\n'
                '    return {"status": "operational", "cluster": "m4-apple-silicon"}\n\n'
                'class OrderProcessor:\n'
                '    def process_order(self, order_id: int):\n'
                '        return {"order_id": order_id, "status": "CONFIRMED"}\n'
            )
            zf.writestr(
                "enterprise_platform/db/schema.sql",
                'CREATE TABLE users (\n'
                '    id BIGINT AUTO_INCREMENT PRIMARY KEY,\n'
                '    email VARCHAR(255) UNIQUE NOT NULL,\n'
                '    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n'
                ') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n'
            )
        
        zip_bytes = zip_buffer.getvalue()
        files = {"file": ("enterprise_platform.zip", zip_bytes, "application/zip")}
        data = {
            "name": "enterprise-platform-core",
            "description": "Multi-tier enterprise microservices with Grounded RAG understanding."
        }
        import_resp = await client.post("/api/v1/projects/import/zip", headers=headers, data=data, files=files)
        project_id = import_resp.json()["id"]

        # Wait for file scanning
        for _ in range(15):
            st_resp = await client.get(f"/api/v1/projects/{project_id}/status", headers=headers)
            if st_resp.json().get("status") in ("READY", "FAILED"):
                break
            await asyncio.sleep(0.5)

        # Trigger indexing
        await client.post(f"/api/v1/projects/{project_id}/index", headers=headers)
        for _ in range(25):
            idx_resp = await client.get(f"/api/v1/projects/{project_id}/index/status", headers=headers)
            if idx_resp.json().get("status") == "completed":
                print("Project indexed successfully!")
                break
            await asyncio.sleep(0.8)

    # Launch headless Chrome
    profile_dir = f"/tmp/chrome-phase4-ss-{timestamp}"
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9222",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1560,950",
    ])

    await asyncio.sleep(2.0)

    try:
        targets_url = "http://127.0.0.1:9222/json"
        req = urllib.request.urlopen(targets_url)
        targets = json.loads(req.read().decode())
        ws_url = targets[0]["webSocketDebuggerUrl"]

        async with websockets.connect(ws_url, max_size=50_000_000) as ws:
            await send_cdp(ws, "Page.enable", req_id=1)
            await send_cdp(ws, "Runtime.enable", req_id=2)
            await send_cdp(ws, "Emulation.setDeviceMetricsOverride", {
                "width": 1560,
                "height": 950,
                "deviceScaleFactor": 1,
                "mobile": False,
            }, req_id=3)

            # Step 1: Login
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/login"}, req_id=10)
            await asyncio.sleep(1.5)
            await evaluate(ws, f'''
                document.querySelector('input[type="email"]').value = "{test_user['email']}";
                document.querySelector('input[type="email"]').dispatchEvent(new Event('input', {{ bubbles: true }}));
                document.querySelector('input[type="password"]').value = "{test_user['password']}";
                document.querySelector('input[type="password"]').dispatchEvent(new Event('input', {{ bubbles: true }}));
                document.querySelector('button[type="submit"]').click();
            ''', req_id=11)
            await asyncio.sleep(1.5)

            # Step 2: Navigate to Project Workspace
            print(f"Navigating to Project Workspace for {project_id}...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/projects/{project_id}"}, req_id=12)
            await asyncio.sleep(2.0)

            # Capture 1: phase4_chat_workspace.png (3-pane layout with starter prompts)
            print("Capturing phase4_chat_workspace.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase4_chat_workspace.png"), req_id=13)

            # Step 3: Click starter prompt or submit question in chat
            print("Submitting question to AI Codebase Chat...")
            await evaluate(ws, '''
                const buttons = Array.from(document.querySelectorAll('button'));
                const starter = buttons.find(b => b.textContent && b.textContent.includes('authentication'));
                if (starter) {
                    starter.click();
                } else {
                    const textarea = document.querySelector('textarea');
                    if (textarea) {
                        textarea.value = "How does authentication work in TokenAuthenticator?";
                        textarea.dispatchEvent(new Event('input', { bubbles: true }));
                        const sendBtn = textarea.parentElement.querySelector('button');
                        if (sendBtn) sendBtn.click();
                    }
                }
            ''', req_id=14)

            # Wait for AI response to arrive and render citations
            await asyncio.sleep(3.5)

            # Capture 2: phase4_grounded_answer.png
            print("Capturing phase4_grounded_answer.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase4_grounded_answer.png"), req_id=15)

            # Capture 3: phase4_source_citations.png
            print("Capturing phase4_source_citations.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase4_source_citations.png"), req_id=16)

            # Step 4: Click the citation card to jump to line in Monaco editor
            print("Clicking CitationCard to trigger Monaco Editor jump-to-line...")
            await evaluate(ws, '''
                const citationCard = document.querySelector('div[class*="cursor-pointer group"]');
                if (citationCard) citationCard.click();
            ''', req_id=17)
            await asyncio.sleep(2.0)

            # Capture 4: phase4_monaco_citation_navigation.png
            print("Capturing phase4_monaco_citation_navigation.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase4_monaco_citation_navigation.png"), req_id=18)

            # Step 5: Start a second conversation to capture conversation history
            print("Creating second conversation...")
            await evaluate(ws, '''
                const buttons = Array.from(document.querySelectorAll('button'));
                const newChatBtn = buttons.find(b => b.textContent && b.textContent.includes('New Chat'));
                if (newChatBtn) newChatBtn.click();
            ''', req_id=19)
            await asyncio.sleep(1.5)

            await evaluate(ws, '''
                const textarea = document.querySelector('textarea');
                if (textarea) {
                    textarea.value = "Explain the database schema in db/schema.sql.";
                    textarea.dispatchEvent(new Event('input', { bubbles: true }));
                    const sendBtn = textarea.parentElement.querySelector('button');
                    if (sendBtn) sendBtn.click();
                }
            ''', req_id=20)
            await asyncio.sleep(3.5)

            # Capture 5: phase4_conversation_history.png
            print("Capturing phase4_conversation_history.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase4_conversation_history.png"), req_id=21)

    finally:
        print("Terminating headless Chrome process...")
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            chrome_proc.kill()

    print("Phase 4 screenshot workflow completed successfully!")

if __name__ == "__main__":
    asyncio.run(main())
