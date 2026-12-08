# SentinelGuard — AI Behavioral Analysis & Threat Engine

> **Status: FULLY IMPLEMENTED & OPERATIONAL (Phase 4)**

## Architecture Overview

The SentinelGuard AI Engine (`ai-engine/`) provides real-time behavioral analysis, unsupervised statistical anomaly detection, and explainable threat scoring across enrolled Windows endpoints.

```
       [ Windows Agent Telemetry (Phase 3) ]
                         │
                         ▼
        [ PostgreSQL 16 (endpoint_events) ]
                         │
         ┌───────────────┴───────────────┐
         ▼                               ▼
 [ Feature Window Aggregator ]  [ Statistical Baselines ]
  - 15-minute tumbling windows   - Median, IQR, MAD (Robust)
  - 18 numerical privacy features - Cold-start state tracking
         │                               │
         └───────────────┬───────────────┘
                         ▼
           [ Composite Anomaly Engine ]
          ┌──────────────┴──────────────┐
          ▼                             ▼
   [ Isolation Forest ]         [ Deterministic Rules ]
   - 100 Estimators             - Process Bursts (>25/win)
   - Calibrated 0-100 Scoring   - USB Frequency Bursts
   - Joblib Persistence        - Off-Hours / Screen Bursts
          └──────────────┬──────────────┘
                         ▼
          [ Explainable AI Explainer ]
          - Factual deviations & attribution breakdown
          - Zero raw content / privacy preservation
                         ▼
  [ REST API (FastAPI) on :8001 / Internal Auth Header ]
                         │
                         ▼
  [ Spring Boot Backend (:8080) & Admin Dashboard (:5173) ]
```

---

## Strict Privacy Guarantees

In accordance with enterprise data protection standards and ethical telemetry design:
- **Zero Content Inspection**: No clipboard strings, files, or sensitive hashes are ever parsed or stored.
- **Zero Keystroke / Screen Recording**: Keystroke dynamics and screen pixel capture are strictly prohibited.
- **Statistical-Only Features**: Telemetry is abstracted purely into 18 numerical metadata dimensions (event frequencies, rates, process counts, off-hours flags).

---

## REST API Specification (`:8001`)

All non-health endpoints require the `X-Internal-Service-Key` header.

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/health` | Public liveness probe |
| `GET` | `/api/v1/ai/status` | Current AI engine health, model metadata, and baseline stats |
| `POST` | `/api/v1/ai/train` | Triggers retraining and statistical baseline computation |
| `POST` | `/api/v1/ai/analyze` | Triggers batch anomaly scan across active telemetry windows |
| `GET` | `/api/v1/ai/anomalies` | Paginated behavioral anomaly records with filtering |
| `GET` | `/api/v1/ai/anomalies/{id}` | Detailed anomaly record with factor attribution |
| `GET` | `/api/v1/ai/anomalies/{id}/events` | Direct audit drilldown linking anomaly to source events |
| `GET` | `/api/v1/ai/devices/{id}/behavior` | Behavioral profile & baseline metrics for a specific device |
| `GET` | `/api/v1/ai/employees/{id}/behavior` | Aggregated behavioral profile for an employee |
| `GET` | `/api/v1/ai/models` | List of versioned Isolation Forest models |

---

## Local Development & Testing

### Running the Python Service
```bash
cd ai-engine
python -m uvicorn src.main:app --host 0.0.0.0 --port 8001 --reload
```

### Running Automated Test Suite
```bash
cd ai-engine
python -m pytest -v
```
All 28 unit and end-to-end integration tests execute in < 3 seconds.
