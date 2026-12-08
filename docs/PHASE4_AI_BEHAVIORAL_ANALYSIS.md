# SentinelGuard — Phase 4: AI-Powered Behavioral Analysis & Insider Threat Detection

## Executive Summary

Phase 4 introduces an enterprise-grade, unsupervised machine learning and statistical behavioral analysis system into SentinelGuard. Operating on high-volume endpoint telemetry captured by Phase 3 sensors (Process, USB, Clipboard metadata, and Screen Applications), Phase 4 constructs privacy-preserving numerical feature windows, maintains robust entity-level statistical baselines, detects non-linear behavioral anomalies using Isolation Forests, and provides transparent, human-readable explanations for security analysts.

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

## 1. Zero-Content Privacy Guarantees

In strict compliance with workplace privacy and ethical telemetry design:
- **Zero Raw Clipboard Inspection**: No copied text, documents, credentials, or file hashes are ever stored or processed by the AI engine. Clipboard telemetry is strictly represented by numerical metadata (`clipboard_change_count`, `clipboard_text_count`, `clipboard_files_count`, `clipboard_burst_count`).
- **Zero Keystroke Logging**: Keystrokes and typing patterns are never collected.
- **Zero Screen Recording**: Screen pixel capture, optical character recognition (OCR), and window content recording are prohibited. Window tracking is restricted to application process names (`explorer.exe`, `chrome.exe`) and duration.
- **Data Minimization**: The AI engine consumes only aggregated mathematical abstractions within 15-minute time windows.

---

## 2. Feature Engineering & Schema Specification

All behavioral telemetry is converted into fixed-dimension numerical vectors governed by `FEATURE_SCHEMA_VERSION = "v1.0"`.

### Feature Vector Dimensions (18 Numerical Features)

| Feature Name | Category | Description |
|---|---|---|
| `total_event_count` | Activity | Total telemetry volume across all sensors in window |
| `event_rate_per_min` | Activity | Average event transmission density per minute |
| `process_start_count` | Process | Total count of newly spawned processes |
| `process_stop_count` | Process | Total count of terminated processes |
| `unique_process_count` | Process | Count of distinct process executable names |
| `process_start_rate_per_min` | Process | Process creation frequency per minute |
| `usb_connect_count` | USB | Count of hardware plug/mount events |
| `usb_disconnect_count` | USB | Count of hardware unmount events |
| `unique_usb_devices` | USB | Distinct vendor/product hardware identifiers |
| `clipboard_change_count` | Clipboard | Total clipboard update notifications |
| `clipboard_text_count` | Clipboard | Count of plain text clipboard updates |
| `clipboard_files_count` | Clipboard | Count of file/object clipboard copies |
| `clipboard_burst_count` | Clipboard | Rapid succession copy operations within 30s |
| `screen_app_count` | Screen | Count of distinct focused foreground applications |
| `screen_app_switches` | Screen | Frequency of active window focus transitions |
| `hour_of_day` | Temporal | Window starting hour in local time (0.0 – 23.0) |
| `is_weekend` | Temporal | Binary flag (1.0 = Saturday/Sunday, 0.0 = Weekday) |
| `is_after_hours` | Temporal | Binary flag (1.0 = outside 08:00–19:00, 0.0 = Business Hours) |

---

## 3. Statistical Baselines & Cold-Start Lifecycle

Baselines are maintained hierarchically (`DEVICE` -> `EMPLOYEE` -> `DEPARTMENT` -> `GLOBAL`) using outlier-resistant non-parametric statistics:
- **Median**: Central tendency measure unaffected by extreme anomalies.
- **Interquartile Range (IQR)**: Dispersion metric measuring the middle 50% ($Q_{75} - Q_{25}$).
- **Median Absolute Deviation (MAD)**: Robust estimate of statistical variance:
  $$\text{MAD} = \text{median}(|X_i - \text{median}(X)|)$$
- **Scale Factor**: $\text{Scale} = \max(\text{MAD} \times 1.4826, \text{IQR} / 1.349, 1.0)$, preventing division by zero on static telemetry.

### Cold-Start State Machine

```
  [ Window Count = 0 ] ──▶ INSUFFICIENT_DATA (Fallback to Global/Department Baseline)
           │
  [ Window Count: 1 – 7 ] ──▶ LIMITED_HISTORY (Low Confidence Scoring, Strict Thresholds)
           │
  [ Window Count ≥ 8 ] ──▶ ACTIVE (Fully Calibrated Individual Baseline)
```

---

## 4. Unsupervised Anomaly Detection (Isolation Forest)

The ML detector isolates multi-dimensional behavioral outliers using an ensemble of decision trees:
- **Algorithm**: `sklearn.ensemble.IsolationForest`
- **Hyperparameters**: `n_estimators=100`, `contamination=0.05`, `random_state=42`, `bootstrap=False`.
- **Pre-processing**: Missing feature imputation via median strategy.
- **Score Calibration**: Decision values ($s \in [-0.5, 0.5]$) are converted into a standard enterprise security scale ($[0.0, 100.0]$):
  $$z = \frac{\mu_{\text{decision}} - s}{\sigma_{\text{decision}}}$$
  $$\text{Score} = \frac{100}{1 + e^{-2.5 \cdot z + 0.4}}$$
  - Normal baseline behavior produces scores between **10.0 and 40.0**.
  - Moderate anomalies fall between **50.0 and 69.0** (`SUSPICIOUS`).
  - Severe multi-dimensional outliers exceed **70.0** (`ANOMALOUS` / `HIGH` / `CRITICAL`).

---

## 5. Explainable AI & Rule Fusing Engine

To prevent "black box" decisions, the SentinelGuard Anomaly Engine evaluates deterministic security rules alongside machine learning:

1. **`RULE_PROCESS_BURST`**: Triggered when `process_start_count > 25` and deviation factor $> 3.5\times$.
2. **`RULE_USB_FREQUENCY`**: Triggered when $\ge 2$ USB connections occur within a single window.
3. **`RULE_CLIPBOARD_BURST`**: Triggered when rapid clipboard sequences exceed normal transfer rates.
4. **`RULE_SCREEN_APP_UNUSUAL`**: Triggered when execution of administrative shells (`cmd.exe`, `powershell.exe`) occurs in an unauthorized context.
5. **`RULE_OFF_HOURS_ACTIVITY`**: Triggered when significant activity occurs outside defined organizational hours.

### Transparent Analyst Explanations

Each anomaly includes structured factual explanations:
```json
{
  "reasons_json": [
    {
      "type": "MACHINE_LEARNING",
      "feature": "composite_telemetry_vector",
      "observedValue": 80.22,
      "baselineValue": 35.0,
      "severity": "HIGH",
      "description": "Isolation Forest identified non-linear multidimensional divergence from baseline telemetry clusters (Anomaly Score: 80.2/100)."
    },
    {
      "type": "STATISTICAL_DEVIATION",
      "feature": "total_event_count",
      "observedValue": 583.0,
      "baselineValue": 9.0,
      "deviationFactor": 63.8,
      "severity": "HIGH",
      "description": "Aggregate volume of all endpoint telemetry events in window: Observed 583.0 compared with baseline median 9.0 (63.8x deviation)."
    }
  ]
}
```

---

## 6. Database Schema & Flyway Migration (`V4`)

The PostgreSQL 16 schema was extended via `V4__ai_behavioral_analysis.sql`:

1. **`ai_models`**: Tracks versioned ML model artifacts, hyper-parameters, training metrics, and active detector status.
2. **`behavioral_feature_windows`**: Stores aligned 15-minute feature vectors with unique constraint `(device_id, window_start, window_end)`.
3. **`behavioral_baselines`**: Persists non-parametric statistical baselines for devices, employees, and departments.
4. **`behavioral_anomalies`**: Stores detected behavioral anomalies, risk classifications, scores (0–100), and factor attributions.
5. **`anomaly_events`**: Cross-reference table joining `behavioral_anomalies.id` with `endpoint_events.id`, enabling administrative drilldown to the exact audit events that triggered the anomaly.

---

## 7. Spring Boot Backend Architecture

Spring Boot 3 acts as the orchestrator and security gateway between the React Admin Dashboard and Python AI Engine:
- **Client**: `AiEngineClient.java` utilizes `RestTemplate` configured with 10-second connect and 45-second read timeouts, authenticated via internal header `X-Internal-Service-Key`.
- **Service**: `AiAdminService.java` manages model lifecycle, anomaly retrieval, baseline queries, and fallback handling when the AI engine is retraining.
- **REST Controller**: `AdminAiController.java` (`/api/v1/admin/ai/**`) secured with `@PreAuthorize("hasRole('ADMIN')")`.

---

## 8. React Operator Dashboard (`AiAnalyticsPage.jsx`)

The frontend console features a dedicated **AI Behavioral Analytics** module (`dashboard/src/pages/AiAnalyticsPage.jsx`):
- **Overview Dashboard**: Status cards for Active Model Version, Total Feature Windows, Monitored Devices, and Open Anomalies.
- **Anomaly Explorer**: Filterable table with classification badges, severity indicators, anomaly scores, and search.
- **Anomaly Inspection Modal**: Shows full contributing factor breakdown and allows analysts to view the underlying raw telemetry audit events.
- **Employee & Device Profiling**: Per-entity behavioral profile viewer detailing baseline medians, MAD scales, and cold-start state.
- **Model Management & Retraining**: Displays all registered Isolation Forest models and includes a manual trigger modal to retrain models across historical telemetry.

---

## 9. Verification & Test Results

### 1. Spring Boot Integration Tests (Java)
```powershell
cd backend
.\mvnw.cmd test
```
- **Results**: 24/24 tests passing (100% success rate).
- Validates entity mapping, repository queries, Spring Security RBAC, JWT validation, and AI DTO serialization.

### 2. Python Unit & End-to-End Tests (AI Engine)
```powershell
cd ai-engine
python -m pytest -v
```
- **Results**: 28/28 tests passing (100% success rate).
  - `test_api_endpoints.py`: 6 tests covering auth, health, status, and anomaly queries.
  - `test_baseline_model.py`: 3 tests covering robust statistics, zero-variance scaling, and cold-start transitions.
  - `test_behavioral_rules.py`: 4 tests covering process bursts, USB frequency, screen app, and off-hours rules.
  - `test_composite_detector.py`: 3 tests covering ML and rule fusion.
  - `test_e2e_phase4.py`: 6 tests verifying live PostgreSQL schema, feature extraction, zero-content privacy, anomaly persistence, and audit event linking.
  - `test_feature_extractor.py`: 3 tests covering aggregation logic.
  - `test_isolation_forest.py`: 3 tests covering score calibration, deterministic seed, and joblib reloading.

### 3. Frontend Production Build (Vite)
```powershell
cd dashboard
npm run build
```
- **Results**: 1,976 modules transformed, zero syntax or bundling errors.

---

## 10. Operational Runbook

### Starting PostgreSQL
```powershell
docker compose up -d postgres
```

### Starting the AI Engine
```powershell
cd ai-engine
python -m uvicorn src.main:app --host 0.0.0.0 --port 8001
```

### Starting Spring Boot Backend
```powershell
cd backend
.\mvnw.cmd spring-boot:run
```

### Starting the Dashboard
```powershell
cd dashboard
npm run dev
```

---

## 11. Phase 5 Integration Roadmap

Phase 4 establishes the mathematical and behavioral threat intelligence foundation. In **Phase 5 (Automated Incident Response & Orchestration)**:
1. **Dynamic Alerting**: High-severity anomalies ($\ge 85.0$) will trigger real-time incident tickets and Webhook/Slack notifications.
2. **Automated Host Containment**: Administrative containment policies can instruct the Windows Agent to isolate compromised endpoints at the network adapter level.
3. **Session Revocation**: Real-time token revocation will terminate active Windows agent credentials stored in DPAPI when a critical insider threat is confirmed.
4. **Compliance Audit Reports**: Automated executive PDF and CSV compliance report export for regulatory reviews (ISO 27001, SOC 2, HIPAA).
