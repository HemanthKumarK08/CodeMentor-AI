# CodeMentor AI — Local Execution Guide

This document provides exact, verified instructions for running the complete CodeMentor AI platform locally on macOS (Apple Silicon M4, 16 GB RAM).

---

## 1. Prerequisites Checklist

Ensure the following prerequisites are installed and running before starting the servers:

1. **MySQL 8.0+ / 8.4 LTS**
   - Start via Homebrew:
     ```bash
     brew services start mysql
     ```
   - Verify MySQL is listening on port `3306`:
     ```bash
     lsof -nP -iTCP:3306 -sTCP:LISTEN
     ```
   - Ensure the database `codementor_ai` exists:
     ```bash
     mysql -u root -p -e "SHOW DATABASES LIKE 'codementor_ai';"
     ```

2. **Python 3.11**
   - Verify Python version:
     ```bash
     python3.11 --version
     ```

3. **Node.js (v18+) & npm**
   - Verify Node and npm:
     ```bash
     node -v
     npm -v
     ```

---

## 2. Quick Start (Using Helper Scripts)

From the project root directory (`/Users/hemanthkumark/College/BIT/Gen AI`):

### Terminal 1: Backend API Gateway
```bash
./run_backend.sh
```
*Starts Uvicorn on `http://127.0.0.1:8000` with hot-reload enabled.*

### Terminal 2: Frontend Client
```bash
./run_frontend.sh
```
*Starts Vite development server on `http://127.0.0.1:5173` with proxy to backend.*

---

## 3. Manual Startup Instructions

If you prefer running commands manually:

### Terminal 1: Backend Server (FastAPI + Uvicorn)
```bash
cd backend
source .venv/bin/activate
uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
*(Note: `uvicorn app.main:app --reload` also works interchangeably due to the `app/main.py` entrypoint shim).*

### Terminal 2: Frontend Application (React + Vite)
```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```

---

## 4. Application Endpoints & URLs

| Service / Interface | Local URL | Description |
| :--- | :--- | :--- |
| **Frontend Web App** | [http://127.0.0.1:5173](http://127.0.0.1:5173) | Primary CodeMentor AI developer dashboard & workspace |
| **Backend Root Health** | [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) | System health & version check (`status: healthy`) |
| **API v1 Health** | [http://127.0.0.1:8000/api/v1/health](http://127.0.0.1:8000/api/v1/health) | REST API v1 health endpoint |
| **Interactive API Docs** | [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs) | Swagger UI for exploring all 24 REST endpoints |
| **OpenAPI Schema** | [http://127.0.0.1:8000/api/v1/openapi.json](http://127.0.0.1:8000/api/v1/openapi.json) | OpenAPI 3.1.0 machine-readable schema |

---

## 5. Troubleshooting Common Port Conflicts

### Port 8000 Conflict (`[Errno 48] Address already in use`)
If port 8000 is occupied by an orphaned process or background daemon:
1. Inspect the process holding port 8000:
   ```bash
   lsof -nP -iTCP:8000 -sTCP:LISTEN
   ```
2. Note the PID from the output (e.g. `23456`).
3. Terminate the process safely:
   ```bash
   kill -15 <PID>
   ```
4. Verify port 8000 is free:
   ```bash
   lsof -nP -iTCP:8000 -sTCP:LISTEN
   ```

### Port 5173 Conflict
If port 5173 is occupied:
1. Check the listening process:
   ```bash
   lsof -nP -iTCP:5173 -sTCP:LISTEN
   ```
2. Terminate the stale Node process:
   ```bash
   kill -15 <PID>
   ```

---

## 6. Running Test Suites

Verify backend and frontend integrity before starting development:

### Backend Test Suite (54 Tests)
```bash
cd backend
.venv/bin/pytest -v
```

### Frontend Test Suite (15 Tests)
```bash
cd frontend
npm test -- --run
```

### Frontend Production Build
```bash
cd frontend
npm run build
```
