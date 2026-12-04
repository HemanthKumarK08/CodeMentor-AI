# CodeMentor AI — Intelligent Code Understanding Platform

[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com/)
[![React](https://img.shields.io/badge/React-18.2-61DAFB.svg)](https://reactjs.org/)
[![Tailwind CSS](https://img.shields.io/badge/TailwindCSS-3.4-38B2AC.svg)](https://tailwindcss.com/)
[![MySQL](https://img.shields.io/badge/MySQL-8.0-4479A1.svg)](https://www.mysql.com/)
[![ChromaDB](https://img.shields.io/badge/ChromaDB-0.4+-FF6F61.svg)](https://www.trychroma.com/)
[![License](https://img.shields.io/badge/License-Academic-lightgrey.svg)]()

> **Master of Computer Applications (MCA) Final Year Project**  
> *Developed by: Google Antigravity & Senior Engineering Team*  
> *Academic Year: 2026*

---

## 1. PROJECT OVERVIEW

**CodeMentor AI** is a production-grade, AI-powered software repository intelligence platform. It enables software engineers, architects, and technical evaluators to deeply explore, query, visualize, debug, document, and generate tests for complex source codebases through secure ZIP archive uploads and public GitHub repository imports.

Unlike naive LLM wrappers that dump entire files into context windows, CodeMentor AI employs a **Hybrid Retrieval-Augmented Generation (RAG)** architecture combining:
1. **Native Tree-sitter C grammar parsing** for precise Abstract Syntax Tree (AST) symbol extraction.
2. **Local Sentence Transformers** (`all-MiniLM-L6-v2`) with Apple Silicon Metal Performance Shaders (MPS) hardware acceleration.
3. **Isolated ChromaDB vector storage** per tenant project.
4. **Deterministic Grounded Fallbacks** providing 100% verifiable source code citations without hallucinations.

---

## 2. PROBLEM STATEMENT & OBJECTIVES

### The Problem
Modern software codebases are large, interconnected, and heterogeneous. Onboarding developers, navigating foreign architectures, debugging stack traces, and writing comprehensive test suites require hours of manual code inspection. Existing cloud-only code assistants often suffer from hallucinated API calls, unverified source citations, lack of structural understanding, and security risks associated with uncontained code execution.

### Key Objectives
- **Secure Codebase Ingestion:** Ingest ZIP archives and GitHub repositories with strict protection against ZipSlip directory traversal, decompression bombs, and SSRF.
- **Syntactic & Semantic Understanding:** Parse multi-language code (Python, JavaScript, TypeScript, Java, SQL) into structured symbols, call graphs, and semantic chunks.
- **Zero-Hallucination AI Q&A:** Ground all AI answers in verified source slices with exact line-range citations (`[Source 1] path/to/file.py:10-25`).
- **Interactive Architecture Visualization:** Dynamically generate interactive Cytoscape and Mermaid architectural dependency graphs.
- **Safe AI Debugging & Patching:** Diagnose stack traces, generate AST-validated code fixes, and enforce human approval with atomic pre-patch backup snapshots and rollback.
- **Host Sandbox Isolation:** Enforce a **Safe-Disabled test execution mode** to prevent untrusted repository code from executing on the host machine.

---

## 3. CORE FEATURES

```
+----------------------------------------------------------------------------------------------------+
|                                    CODEMENTOR AI CORE MODULES                                      |
+----------------------------------------------------------------------------------------------------+
| 1. Codebase & RAG Chat:    Interactive chat with verified clickable source code citations.         |
| 2. File & Symbol Explorer: Hierarchical tree + Monaco Editor + AST symbol search.                  |
| 3. Architecture Analyzer:  Cytoscape + Mermaid graph visualizer with module and route detectors.   |
| 4. AI Debugger:            Stacktrace parsing, severity classification, patch diffs, and rollback. |
| 5. Documentation Engine:   Automated README, API reference, and Architecture doc generator.        |
| 6. Test Suite Generator:   Framework detection (pytest/JUnit) with Safe-Disabled run mode.         |
| 7. Multi-Tenant Security:  Argon2id hashing, JWT, BOLA/IDOR isolation, and strict CSP headers.     |
+----------------------------------------------------------------------------------------------------+
```

---

## 4. ARCHITECTURE OVERVIEW

```
                                      +--------------------+
                                      |   React 18 / Vite  |
                                      | (Tailwind, Monaco) |
                                      +---------+----------+
                                                | (HTTPS/REST)
                                      +---------v----------+
                                      |    FastAPI Gateway |
                                      | (Uvicorn, Rate Lim)|
                                      +----+----------+----+
                                           |          |
              +----------------------------+          +----------------------------+
              | (SQLAlchemy / PyMySQL)                                             | (Persistent Client)
     +--------v--------+                                                  +--------v--------+
     |    MySQL 8.0    |                                                  |    ChromaDB     |
     | (23 App Tables) |                                                  | (Vector Store)  |
     +-----------------+                                                  +-----------------+
              |                                                                    |
              +----------------------------+          +----------------------------+
                                           |          |
                                      +----v----------v----+
                                      |  Hybrid RAG Engine |
                                      | - Tree-sitter AST  |
                                      | - all-MiniLM-L6-v2 |
                                      | - Grounded Gemini  |
                                      +--------------------+
```

---

## 5. TECHNOLOGY STACK

| Tier | Component | Version | Role in Platform |
| :--- | :--- | :--- | :--- |
| **Frontend** | React | 18.2.0 | Reactive component UI and workspace state management |
| **Frontend** | Vite | 5.4.x | Next-generation frontend build tooling and HMR dev server |
| **Frontend** | Tailwind CSS | 3.4.x | Dark-first design system and responsive layout styling |
| **Frontend** | Monaco Editor | 0.56+ | VSCode-grade syntax-highlighted source code editor |
| **Frontend** | Cytoscape / ELK | 3.28 / 0.9 | High-performance graph layouts for architecture visualizer |
| **Frontend** | Mermaid.js | 12.3+ | Declarative sequence, class, and architectural diagramming |
| **Backend** | Python | 3.11.x | Core backend programming runtime |
| **Backend** | FastAPI | 0.110+ | Asynchronous high-throughput ASGI REST API gateway |
| **Backend** | Uvicorn | 0.54+ | Production-grade ASGI web server |
| **Backend** | SQLAlchemy | 2.1.x | Parameterized ORM and connection pooling |
| **Backend** | Alembic | 1.20+ | Version-controlled relational database schema migrations |
| **Backend** | Tree-sitter | 0.26+ | Native C grammar parsers (Python, JS, TS, Java, SQL) |
| **Backend** | Sentence Transformers | 6.3+ | `all-MiniLM-L6-v2` dense vector embedding engine (MPS) |
| **Database** | MySQL Server | 8.0.x | Relational persistence (users, projects, files, symbols) |
| **Vector DB** | ChromaDB | 0.4.22+ | In-process persistent vector database with HNSW indexing |
| **AI Model** | Google Gemini API | 2.0 Flash | Foundation LLM with deterministic grounded fallback synthesis |

---

## 6. SYSTEM REQUIREMENTS

- **Operating System:** macOS (Apple Silicon M1/M2/M3/M4 recommended), Linux (Ubuntu 22.04+ LTS), or Windows 11 (WSL2).
- **RAM:** Minimum 8 GB (16 GB Unified Memory recommended for Apple Silicon).
- **Disk Space:** Minimum 5 GB free disk space for PyTorch weights and indexed vaults.
- **Runtimes:** Python 3.11+ and Node.js v20+ LTS.
- **Database:** MySQL Server 8.0 running locally on port 3306.

---

## 7. INSTALLATION & SETUP

### Step 1: Clone Repository
```bash
git clone <repository-url>
cd "CodeMentor AI"
```

### Step 2: Backend Virtual Environment & Dependencies
```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

### Step 3: Environment Configuration
Create `backend/.env` (refer to `backend/.env.example` if available):
```env
PROJECT_NAME="CodeMentor AI"
VERSION="0.1.0"
ENVIRONMENT="development"
SECRET_KEY="replace_with_a_secure_random_string_min_32_characters"
DATABASE_URL="mysql+pymysql://codementor:codementor_dev_2026@127.0.0.1:3306/codementor_ai"
CHROMA_PERSIST_DIR="storage/chroma/persistent"
GEMINI_API_KEY="your_google_gemini_api_key"
EMBEDDING_BATCH_SIZE=32
COOKIE_SECURE=False
```

### Step 4: Database Setup & Migrations
Ensure MySQL is active and the database exists:
```bash
mysql -u root -p -e "CREATE DATABASE IF NOT EXISTS codementor_ai CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;"
```
Execute database migrations via Alembic:
```bash
cd backend
.venv/bin/alembic upgrade head
```

### Step 5: Frontend Dependencies
```bash
cd ../frontend
npm install
```

---

## 8. STARTING THE PLATFORM

### Start Backend Server
```bash
cd backend
.venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --reload
```
*API Swagger Documentation is accessible at:* `http://127.0.0.1:8000/docs`

### Start Frontend Server
```bash
cd frontend
npm run dev -- --host 127.0.0.1 --port 5173
```
*Frontend Web Application is accessible at:* `http://127.0.0.1:5173`

---

## 9. TESTING & VERIFICATION

### Execute Backend Test Suite (Pytest)
```bash
cd backend
.venv/bin/pytest -v
```
*Expected: 175 passed in ~28 seconds.*

### Execute Frontend Component Suite (Vitest)
```bash
cd frontend
npm test
```
*Expected: 26 passed across 9 test files in ~1.2 seconds.*

### Execute Production Bundle Compilation
```bash
cd frontend
npm run build
```
*Expected: Clean build of 58 optimized asset chunks in ~8.8 seconds.*

---

## 10. SECURITY CONSIDERATIONS

- **Zero Host Code Execution:** Untrusted user code and generated test scripts are **never executed on the host OS**. Safe-Disabled mode is permanently enforced.
- **ZipSlip & Decompression Bomb Protection:** Strict path canonicalization (`safe_join`) and a 250 MB extraction quota prevent traversal attacks.
- **SSRF Hardening:** Public GitHub imports reject loopbacks (`127.0.0.1`) and private subnets, cloning with `-c protocol.ext.allow=never` and immediately purging `.git` metadata.
- **Cryptographic Password Hashing:** User passwords are encrypted with Argon2id ($m=65536$, $t=2$, $p=1$).
- **Defense-in-Depth HTTP Headers:** Injects `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, and HTTP-Only session cookies.

---

## 11. DEMONSTRATION & SCREENSHOTS

Empirical visual evidence captured during automated testing:
- **Project Workspace:** [workspace_desktop_1440x900.png](file:///Users/hemanthkumark/College/BIT/Gen%20AI/docs/assets/phase_9_4/workspace_desktop_1440x900.png)
- **TopBar Project Switcher:** [topbar_project_switcher_open.png](file:///Users/hemanthkumark/College/BIT/Gen%20AI/docs/assets/phase_9_4/topbar_project_switcher_open.png)
- **Architecture Visualizer:** [architecture_desktop_1440x900.png](file:///Users/hemanthkumark/College/BIT/Gen%20AI/docs/assets/phase_9_4/architecture_desktop_1440x900.png)
- **AI Debugger:** [debugger_desktop_1440x900.png](file:///Users/hemanthkumark/College/BIT/Gen%20AI/docs/assets/phase_9_4/debugger_desktop_1440x900.png)
- **Grounded Chat with Citations:** [uat_09_rag_chat_citation.png](file:///Users/hemanthkumark/College/BIT/Gen%20AI/docs/assets/phase_9_6/uat_09_rag_chat_citation.png)

---

## 12. KNOWN LIMITATIONS & FUTURE WORK

1. **Safe-Disabled Test Execution:** Test execution on the host is intentionally disabled for safety. Future versions can incorporate an ephemeral, rootless Docker container sandbox for automated test execution.
2. **Repository Size Limits:** Standard ZIP ingestion is capped at 50 MB compressed / 250 MB extracted. Enterprise monorepos (> 1 GB) require partitioned ingestion.
3. **Public GitHub Support:** Only public HTTPS GitHub repositories are supported; private repositories requiring OAuth2 / SSH tokens will be added in a future update.

---

## 13. ACADEMIC EVALUATION & LICENSE

Developed as part of the MCA Final Year Generative AI curriculum.  
All rights reserved for academic presentation and evaluation.
