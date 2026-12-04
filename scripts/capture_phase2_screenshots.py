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
    print("Preparing test user and test project for Phase 2 screenshots...")
    timestamp = int(time.time())
    test_user = {
        "email": f"phase2_demo_{timestamp}@codementor.ai",
        "password": "DemoPassword#2026!",
        "full_name": "Antigravity Architect",
    }

    async with httpx.AsyncClient(base_url="http://127.0.0.1:8000") as client:
        # Register user
        reg_resp = await client.post("/api/v1/auth/register", json=test_user)
        print(f"Register status: {reg_resp.status_code}")
        
        # Login user
        login_resp = await client.post("/api/v1/auth/login", json={"email": test_user["email"], "password": test_user["password"]})
        login_data = login_resp.json()
        access_token = login_data["access_token"]
        headers = {"Authorization": f"Bearer {access_token}"}
        
        # Create a sample multi-file ZIP archive for testing
        zip_buffer = io.BytesIO()
        with zipfile.ZipFile(zip_buffer, "w", zipfile.ZIP_DEFLATED) as zf:
            zf.writestr(
                "ecommerce_api/main.py",
                '"""\nE-Commerce Microservice API\nBuilt with FastAPI and SQLAlchemy\n"""\n\n'
                'from fastapi import FastAPI, Depends, HTTPException\n'
                'from sqlalchemy.orm import Session\n\n'
                'app = FastAPI(title="E-Commerce API", version="1.0.0")\n\n'
                '@app.get("/health")\ndef health_check():\n    return {"status": "ok", "service": "catalog"}\n\n'
                '@app.get("/products")\ndef list_products(limit: int = 50):\n    return [{"id": 1, "name": "Apple M4 Mac", "price": 1299.00}]\n'
            )
            zf.writestr(
                "ecommerce_api/models/product.py",
                'from sqlalchemy import Column, Integer, String, Float, DateTime\n'
                'from datetime import datetime\n\n'
                'class Product:\n'
                '    __tablename__ = "products"\n'
                '    id = Column(Integer, primary_key=True, index=True)\n'
                '    name = Column(String(255), nullable=False)\n'
                '    sku = Column(String(64), unique=True, index=True)\n'
                '    price = Column(Float, nullable=False)\n'
                '    created_at = Column(DateTime, default=datetime.utcnow)\n'
            )
            zf.writestr(
                "ecommerce_api/db/schema.sql",
                '-- E-Commerce Product Catalog Schema\n'
                '-- Initial migration DDL\n\n'
                'CREATE TABLE IF NOT EXISTS products (\n'
                '    id INT AUTO_INCREMENT PRIMARY KEY,\n'
                '    name VARCHAR(255) NOT NULL,\n'
                '    sku VARCHAR(64) UNIQUE NOT NULL,\n'
                '    price DECIMAL(10, 2) NOT NULL,\n'
                '    stock INT NOT NULL DEFAULT 0,\n'
                '    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP\n'
                ') ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;\n'
            )
            zf.writestr(
                "ecommerce_api/README.md",
                '# E-Commerce Catalog Service\n\n'
                'High-throughput product catalog microservice built for modern cloud workloads.\n\n'
                '## Features\n'
                '- FastAPI high-performance asynchronous endpoints\n'
                '- MySQL relational database backing\n'
                '- Full schema DDL migrations\n'
            )
        
        zip_bytes = zip_buffer.getvalue()
        
        # Upload project via API
        files = {"file": ("ecommerce_api.zip", zip_bytes, "application/zip")}
        data = {
            "name": "ecommerce-catalog-service",
            "description": "High-throughput cloud product catalog service with MySQL DDL schema."
        }
        import_resp = await client.post("/api/v1/projects/import/zip", headers=headers, data=data, files=files)
        print(f"ZIP import response: {import_resp.status_code}")
        project_id = import_resp.json()["id"]

        # Wait for background extraction and file scanning
        for _ in range(10):
            st_resp = await client.get(f"/api/v1/projects/{project_id}/status", headers=headers)
            st_data = st_resp.json()
            print(f"Project status: {st_data.get('status')} - stage: {st_data.get('stage')}")
            if st_data.get("status") in ("READY", "FAILED"):
                break
            await asyncio.sleep(0.5)

    # Launch Chrome as subprocess with a unique user data dir
    profile_dir = f"/tmp/chrome-phase2-ss-{timestamp}"
    print(f"Launching headless Chrome on port 9222 with profile {profile_dir}...")
    chrome_proc = subprocess.Popen([
        CHROME_PATH,
        "--headless=new",
        "--remote-debugging-port=9222",
        f"--user-data-dir={profile_dir}",
        "--no-first-run",
        "--no-default-browser-check",
        "--disable-gpu",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    try:
        # Wait for port 9222
        for _ in range(20):
            try:
                with urllib.request.urlopen("http://127.0.0.1:9222/json") as response:
                    pages = json.loads(response.read().decode())
                    if pages:
                        break
            except Exception:
                await asyncio.sleep(0.5)

        with urllib.request.urlopen("http://127.0.0.1:9222/json") as response:
            pages = json.loads(response.read().decode())

        page = next(p for p in pages if p.get("type") == "page")
        ws_url = page["webSocketDebuggerUrl"]
        print(f"Target page ws url: {ws_url}")

        async with websockets.connect(ws_url) as ws:
            # Enable Page and Runtime
            await send_cdp(ws, "Page.enable", req_id=1)
            await send_cdp(ws, "Runtime.enable", req_id=2)
            await send_cdp(ws, "Emulation.setDeviceMetricsOverride", {
                "width": 1440,
                "height": 900,
                "deviceScaleFactor": 2,
                "mobile": False
            }, req_id=3)

            # Navigate to frontend login page
            print("Navigating to login page...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/login"}, req_id=10)
            await asyncio.sleep(2)

            # Fill form using React input value setter
            login_js = f"""
            (async function() {{
                const emailInput = document.querySelector('input[type="email"]');
                const passInput = document.querySelector('input[type="password"]');
                const submitBtn = document.querySelector('button[type="submit"]');
                
                const setNativeValue = (element, value) => {{
                    const valueSetter = Object.getOwnPropertyDescriptor(element, 'value')?.set;
                    const prototype = Object.getPrototypeOf(element);
                    const prototypeValueSetter = Object.getOwnPropertyDescriptor(prototype, 'value')?.set;
                    if (prototypeValueSetter && valueSetter !== prototypeValueSetter) {{
                        prototypeValueSetter.call(element, value);
                    }} else if (valueSetter) {{
                        valueSetter.call(element, value);
                    }} else {{
                        element.value = value;
                    }}
                }};
                
                if (emailInput && passInput && submitBtn) {{
                    setNativeValue(emailInput, "{test_user['email']}");
                    emailInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    setNativeValue(passInput, "{test_user['password']}");
                    passInput.dispatchEvent(new Event('input', {{ bubbles: true }}));
                    
                    await new Promise(r => setTimeout(r, 200));
                    submitBtn.click();
                    return "SUBMITTED";
                }}
                return "ELEMENT_NOT_FOUND";
            }})();
            """
            status = await evaluate(ws, login_js, req_id=11)
            print(f"Login trigger status: {status}")

            # Wait for authentication and redirect to /dashboard
            await asyncio.sleep(3)

            current_url = await evaluate(ws, "window.location.href", req_id=12)
            print(f"Current page URL: {current_url}")

            # 1. Capture /dashboard with imported projects
            print("Capturing /dashboard...")
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase2_dashboard_projects.png"), req_id=20)

            # 2. Capture /import page
            print("Navigating to /import...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/import"}, req_id=30)
            await asyncio.sleep(2)
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase2_import_page.png"), req_id=31)

            # 3. Capture /projects/{project_id} (Repository Explorer with FileTree + Monaco)
            print(f"Navigating to /projects/{project_id}...")
            await send_cdp(ws, "Page.navigate", {"url": f"{FRONTEND_URL}/projects/{project_id}"}, req_id=40)
            await asyncio.sleep(4) # Wait for Monaco Editor & Tree to load
            await capture_screenshot(ws, os.path.join(SCREENSHOTS_DIR, "phase2_repository_explorer.png"), req_id=41)

    finally:
        print("Terminating Chrome subprocess...")
        chrome_proc.terminate()
        chrome_proc.wait()

    print("Phase 2 screenshot capture complete!")

if __name__ == "__main__":
    asyncio.run(main())
