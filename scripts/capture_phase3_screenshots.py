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
    print("Preparing test user and multi-language project for Phase 3 screenshots...")
    timestamp = int(time.time())
    test_user = {
        "email": f"phase3_architect_{timestamp}@codementor.ai",
        "password": "Password#2026!Phase3",
        "full_name": "Antigravity Code Architect",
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
        
        # Create a rich multi-language ZIP archive for Phase 3 testing
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            # Python API
            zf.writestr(
                "cloud_commerce/server.py",
                '"""Cloud Commerce API Server"""\n'
                'import os\nfrom fastapi import FastAPI, Depends\n\n'
                'app = FastAPI(title="CloudCommerce", version="2.5.0")\n\n'
                '@app.get("/health")\n'
                'async def health_check():\n'
                '    """Return health status of service."""\n'
                '    return {"status": "healthy", "service": "commerce-core"}\n\n'
                'class OrderProcessor:\n'
                '    """Processes customer orders and inventory validation."""\n'
                '    def __init__(self, api_key: str):\n'
                '        self.api_key = api_key\n\n'
                '    async def submit_order(self, customer_id: int, items: list) -> dict:\n'
                '        """Submit order to warehouse pipeline."""\n'
                '        total = sum(item.get("price", 0) for item in items)\n'
                '        return {"order_id": 9921, "total": total, "status": "CONFIRMED"}\n'
            )
            # TypeScript Service
            zf.writestr(
                "cloud_commerce/src/authService.ts",
                'export interface UserProfile {\n'
                '  id: string;\n'
                '  email: string;\n'
                '  role: "admin" | "customer";\n'
                '}\n\n'
                'export class TokenAuthenticator {\n'
                '  private secret: string;\n\n'
                '  constructor(secretKey: string) {\n'
                '    this.secret = secretKey;\n'
                '  }\n\n'
                '  public verifyToken(token: string): boolean {\n'
                '    return token.startsWith("ey") && token.length > 20;\n'
                '  }\n'
                '}\n'
            )
            # Java Service
            zf.writestr(
                "cloud_commerce/src/PaymentGateway.java",
                'package com.commerce.payment;\n\n'
                'public class PaymentGateway {\n'
                '    private final String merchantId;\n\n'
                '    public PaymentGateway(String merchantId) {\n'
                '        this.merchantId = merchantId;\n'
                '    }\n\n'
                '    public boolean chargeCreditCard(String cardNum, double amount) {\n'
                '        return amount > 0 && cardNum.length() == 16;\n'
                '    }\n'
                '}\n'
            )
            # SQL Schema
            zf.writestr(
                "cloud_commerce/db/schema.sql",
                '-- Cloud Commerce Database DDL\n\n'
                'CREATE TABLE IF NOT EXISTS orders (\n'
                '    id BIGINT AUTO_INCREMENT PRIMARY KEY,\n'
                '    customer_id BIGINT NOT NULL,\n'
                '    order_status VARCHAR(32) NOT NULL DEFAULT "PENDING",\n'
                '    total_amount DECIMAL(12, 2) NOT NULL,\n'
                '    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n'
                ') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n\n'
                'CREATE INDEX idx_orders_customer ON orders(customer_id);\n'
            )
            # Documentation
            zf.writestr(
                "cloud_commerce/README.md",
                '# Cloud Commerce Intelligence Core\n\n'
                'Distributed microservice backend powering enterprise e-commerce pipelines.\n\n'
                '## Stack\n'
                '- FastAPI Asynchronous Python Backend\n'
                '- TypeScript Auth Provider\n'
                '- Java High-Performance Payment Gateway\n'
                '- MySQL Relational Order Ledger\n'
            )
        
        zip_bytes = zip_buffer.getvalue()
        
        # Upload project via API
        files = {"file": ("cloud_commerce.zip", zip_bytes, "application/zip")}
        data = {
            "name": "cloud-commerce-core",
            "description": "Multi-language enterprise platform featuring Python, TypeScript, Java, and MySQL."
        }
        import_resp = await client.post("/api/v1/projects/import/zip", headers=headers, data=data, files=files)
        print(f"ZIP import response: {import_resp.status_code}")
        project_id = import_resp.json()["id"]

        # Wait for file extraction and scanning
        for _ in range(15):
            st_resp = await client.get(f"/api/v1/projects/{project_id}/status", headers=headers)
            st_data = st_resp.json()
            if st_data.get("status") in ("READY", "FAILED"):
                break
            await asyncio.sleep(0.5)

    # Launch Chrome as subprocess with a clean user profile
    profile_dir = f"/tmp/chrome-phase3-ss-{timestamp}"
    print(f"Launching headless Chrome on port 9222 with profile {profile_dir}...")
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9222",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--window-size=1440,900",
    ])

    await asyncio.sleep(2.0)

    try:
        # Get WebSocket debugger URL from Chrome
        targets_url = "http://127.0.0.1:9222/json"
        req = urllib.request.urlopen(targets_url)
        targets = json.loads(req.read().decode())
        ws_url = targets[0]["webSocketDebuggerUrl"]
        print(f"Connected to Chrome WebSocket: {ws_url}")

        async with websockets.connect(ws_url, max_size=50_000_000) as ws:
            # Enable CDP domains
            await send_cdp(ws, "Page.enable", req_id=1)
            await send_cdp(ws, "Runtime.enable", req_id=2)
            await send_cdp(ws, "DOM.enable", req_id=3)
            await send_cdp(ws, "Emulation.setDeviceMetricsOverride", {
                "width": 1440,
                "height": 900,
                "deviceScaleFactor": 1,
                "mobile": False,
            }, req_id=4)

            # Step 1: Navigate to login and log in
            print("Navigating to login page...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/login"}, req_id=10)
            await asyncio.sleep(1.5)

            # Fill in credentials and submit
            await evaluate(ws, f'''
                document.querySelector('input[type="email"]').value = "{test_user['email']}";
                document.querySelector('input[type="email"]').dispatchEvent(new Event('input', {{ bubbles: true }}));
                document.querySelector('input[type="password"]').value = "{test_user['password']}";
                document.querySelector('input[type="password"]').dispatchEvent(new Event('input', {{ bubbles: true }}));
                document.querySelector('button[type="submit"]').click();
            ''', req_id=11)
            await asyncio.sleep(1.5)

            # Step 2: Navigate to Dashboard and inspect project cards
            print("Viewing Dashboard...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/dashboard"}, req_id=12)
            await asyncio.sleep(1.5)

            # Step 3: Trigger indexing via API so we can capture live state
            async with httpx.AsyncClient(base_url="http://127.0.0.1:8000") as client:
                print(f"Starting indexing job for project {project_id}...")
                idx_res = await client.post(f"/api/v1/projects/{project_id}/index", headers=headers)
                print(f"Indexing job status code: {idx_res.status_code}")

            # Step 4: Navigate to Project Workspace
            print(f"Navigating to Project Workspace for {project_id}...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/projects/{project_id}"}, req_id=13)
            await asyncio.sleep(1.5)

            # Capture screenshot 1: Indexing Progress / Workspace
            print("Capturing phase3_indexing_progress.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase3_indexing_progress.png"), req_id=14)

            # Wait for indexing to complete
            async with httpx.AsyncClient(base_url="http://127.0.0.1:8000", timeout=15.0) as client:
                for attempt in range(25):
                    try:
                        stat = await client.get(f"/api/v1/projects/{project_id}/index/status", headers=headers)
                        if stat.status_code == 200 and stat.json().get("status") == "completed":
                            print("Indexing confirmed completed in backend!")
                            break
                    except Exception as e:
                        print(f"Status poll attempt {attempt} error: {e}")
                    await asyncio.sleep(1.0)

            # Refresh workspace to show completed indexed state
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/projects/{project_id}"}, req_id=15)
            await asyncio.sleep(2.0)

            # Click "Symbols" tab in explorer
            print("Switching to AST Symbols tab in Left Explorer...")
            await evaluate(ws, '''
                const buttons = Array.from(document.querySelectorAll('button'));
                const symbolsBtn = buttons.find(b => b.textContent && b.textContent.includes('Symbols'));
                if (symbolsBtn) symbolsBtn.click();
            ''', req_id=16)
            await asyncio.sleep(1.5)

            # Click on an extracted symbol (e.g. submit_order or OrderProcessor or verifyToken)
            print("Selecting an extracted symbol in SymbolExplorer...")
            await evaluate(ws, '''
                const symbolItems = Array.from(document.querySelectorAll('div[class*="cursor-pointer"]'));
                const target = symbolItems.find(el => el.textContent && (el.textContent.includes('submit_order') || el.textContent.includes('OrderProcessor') || el.textContent.includes('verifyToken')));
                if (target) {
                    target.click();
                } else if (symbolItems.length > 0) {
                    symbolItems[0].click();
                }
            ''', req_id=17)
            await asyncio.sleep(2.0)

            # Capture screenshot 2: Symbol Explorer with Monaco Jump-to-Line and Highlight
            print("Capturing phase3_symbol_explorer.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase3_symbol_explorer.png"), req_id=18)

            # Step 5: Navigate back to Dashboard to see updated "Indexed" card and metrics
            print("Navigating to Dashboard to capture indexed metrics...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/dashboard"}, req_id=19)
            await asyncio.sleep(1.5)

            # Capture screenshot 3: Dashboard with Indexed badge and stats
            print("Capturing phase3_indexing_dashboard.png...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase3_indexing_dashboard.png"), req_id=20)

    finally:
        print("Terminating headless Chrome process...")
        chrome_proc.terminate()
        try:
            chrome_proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            chrome_proc.kill()

    print("Phase 3 screenshot capture workflow finished successfully!")

if __name__ == "__main__":
    asyncio.run(main())
