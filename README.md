# SentinelGuard
## AI-Powered Endpoint Security & Insider Threat Detection System

> **Final-Year Cybersecurity Project** — Monorepo

---

## Architecture Overview

```
Windows Agent (Python + DPAPI)  ──[Heartbeat (30s) / Bearer Auth]──▶  Spring Boot 3 Backend  ──▶  PostgreSQL 16
                                                                             │
                                                                   [JWT Admin Auth]
                                                                             ▼
                                                                  React + Vite Dashboard
```

Spring schedules closed-window analysis through a local FastAPI worker. The worker fits a seeded Isolation Forest, calculates employee-excluded peer statistics, and writes score history and evidence links to PostgreSQL. The React dashboard uses the Spring admin API for investigation and reporting. See the [current architecture, implementation report and API guide](docs/IMPLEMENTATION_REPORT.md).

---

## Monorepo Structure

```
SentinelGuard/
├── agent/          # Python 3.12+ Windows endpoint monitoring agent (DPAPI protected)
├── backend/        # Java 21 Spring Boot 3 REST API (Spring Security, Flyway, JPA)
├── ai-engine/      # FastAPI, scikit-learn, offline leave-one-user-out evaluation
├── dashboard/      # React + Vite + Tailwind CSS admin dashboard
├── docs/           # Project architectural and operational documentation
│   ├── ARCHITECTURE.md
│   ├── SETUP.md
│   ├── PHASE2_TESTING.md
│   └── AGENT_ENROLLMENT.md
├── docker-compose.yml
├── .env.example
├── .gitignore
└── README.md
```

---

## Phase Status

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | PostgreSQL, Spring, local AI service and React dashboard | Local integration deployment |
| 2 | Enrollment, Windows DPAPI, credential revocation and heartbeat | Exercised on Windows |
| 3 | Process, USB, clipboard metadata and screen-application presence | Windows process smoke test and monitor fixtures |
| 4 | Feature windows, trained forest, peer comparison, risk history and explainable alerts | Tested with synthetic observations |
| 5 | Review, investigation notes, exports and offline evaluation | See [measured outcomes and field limitations](docs/IMPLEMENTATION_REPORT.md) |

---

## Run locally on Windows

Install Java 21, Docker Desktop with Linux containers, Node 22.12+ and Python 3.12+. Start each block in a separate PowerShell terminal from the repository root. Keep the Spring and Vite terminals running.

### 1. Initialize settings and start PostgreSQL and the AI service

```powershell
# From project root:
py initialize_local_env.py
docker compose up -d --build
```

### 2. Start Backend (Spring Boot 3)

```powershell
cd backend
.\mvnw.cmd spring-boot:run
```
- Swagger UI: [http://localhost:8080/swagger-ui.html](http://localhost:8080/swagger-ui.html)
- Health check: [http://localhost:8080/api/v1/health](http://localhost:8080/api/v1/health)

### 3. Start Frontend Dashboard

```powershell
cd dashboard
npm.cmd ci
npm.cmd run dev
```
- Dashboard Console: [http://localhost:5173](http://localhost:5173)
- For a fresh database use the bootstrap username and password from the root `.env`. Existing databases keep their administrator.

### 4. Enroll & Run Windows Agent

```powershell
cd agent
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

# 1. Check status
.\.venv\Scripts\python.exe -m src.main status

# 2. Enroll using token generated in the Admin Dashboard
.\.venv\Scripts\python.exe -m src.main enroll

# 3. Start heartbeat service (sends heartbeats every 30s)
.\.venv\Scripts\python.exe -m src.main start
```

---

In the dashboard, create a department and employee, then issue an enrollment token for that employee. Enter it at the agent prompt. The agent defaults to `http://localhost:8080`. Set `SENTINEL_BACKEND_URL` for a different backend. For remote endpoints, configure HTTPS with a trusted certificate before enrollment. The default local stack uses HTTP. An empty database needs observed activity and eligible peers before the analysis views have results.

Use the [isolated demonstration procedure](docs/EVALUATION.md#repeat-the-full-stack-test-on-windows) to populate synthetic observations and exercise a report. That procedure trains the test deployment's active model. Keep its database separate from an existing installation.

## Automated Verification Tests

See the [evaluation and integration guide](docs/EVALUATION.md) for offline LOUO, test coverage, scheduled alert review, and running the full stack against a disposable database.

- **Backend Integration Tests**:
  ```powershell
  cd backend
  .\mvnw.cmd test
  ```
- **Agent Unit Tests**:
  ```powershell
  cd agent
  python -m unittest discover -s tests
  ```
- **Phase 2 Full End-to-End Test**:
  ```powershell
  python test_e2e_phase2.py
  ```
- **Phase 3 Real-Time Telemetry End-to-End Test**:
  ```powershell
  python test_e2e_phase3.py
  ```

See [docs/PHASE3_MONITORING.md](docs/PHASE3_MONITORING.md) for detailed Phase 3 telemetry architecture, APIs, and privacy specifications.
