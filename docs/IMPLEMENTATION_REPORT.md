# SentinelGuard implementation report

## Audit at entry

The existing checkout is a Java 21 / Spring Boot 3.3.4 Maven backend, React/Vite dashboard, Python Windows agent, and Python FastAPI/scikit-learn worker sharing PostgreSQL 16. `Frontend` on this machine is a junction to `dashboard`. V1–V5 cover the system registry, enrollment and credentials, endpoint events, feature windows, models, baselines, anomalies, evidence links, scan checkpoints and incident reviews. The default backend port is 8080. Changes from earlier phases were present in the working tree.

| Area | Entry status | Evidence and gap |
|---|---|---|
| Architecture and enrollment | Implemented | Maven POM, Compose, Spring controllers, React API client, DPAPI identity store, heartbeat loop (30 s default). Previously exercised on Windows. |
| Four monitor families | Implemented | Process and selected application polling, removable storage polling, clipboard sequence and format classification. Screen-app presence cannot establish active recording. Physical peripheral behavior requires verification. |
| Ingestion and retries | Partial | Authenticated batches, UUID uniqueness, SQLite queue, backoff. Check-before-insert races on concurrent delivery; SSE runs before commit; sender clears queue after an incomplete acknowledgement. |
| Features and anomaly model | Implemented | Eighteen window aggregates, robust statistics, persisted seeded forest, training cutoff, scheduled closed-window scans. |
| Peer comparison | Missing live | Offline LOUO isolates employees. Live inference selects device, employee or global baselines, with no subject-excluded peer population or observation-period record. |
| Risk history | Partial | Alert scores, severity, evidence and risk queue exist. Normal decisions lack an immutable score/configuration history. |
| Reviews and exports | Partial | Status transitions and JSON evidence IDs exist. Investigation notes, status UI filter, richer event timeline and CSV export are absent. |
| Dashboard | Partial | Overview, inventory/details, live events, AI, risk and alert/report navigation exist. Settings is disabled and no LOUO page exists. |
| Evaluation | Partial | Functional suites, synthetic offline evaluation and browser integration exist. Concurrent submissions, peer scarcity, restart/retry and new UI paths need coverage. |
| Security and field accuracy | Requires verification | JWT, internal key, hashed device credentials, restricted loopback origins and metadata projection exist. Dependency advisories and production detection accuracy cannot be inferred from code. |

Read-only aggregate counts at audit time: the existing local database held 11 employee records, 11 devices, 14,342 events, 539 feature windows and 256 anomaly records. The separate verification database held 3, 3, 46, 13 and 1 respectively. Provenance and incident labels for the local records are unknown. Only synthetic identities and disposable test deployments are used for new integration exercises.

## Implementation plan

| Milestone | Files and database changes | Interface, dependencies and acceptance check |
|---|---|---|
| 1. Delivery integrity | Spring ingestion, device repository, agent sender and their tests. Retain event UUID constraints. | Preserve batch API. Concurrent retries must account for each item exactly once; identity mismatch and malformed input must fail; queue survives an incomplete acknowledgement. |
| 2. Peer baseline and score history | AI peer statistics module, repository, inference, configuration, V6 additive migration. | Calculate historical peers before scoring, persist comparison and policy with each new decision. Test multiple devices per employee, future windows, peer scarcity, and deterministic calculations. |
| 3. Investigation and dashboard | Spring AI admin endpoints, review service, React alerts, LOUO and settings views. Add nullable review note. | Expose paginated decisions, active non-secret settings, notes, filters, event timeline and exports. Verify authenticated API and browser paths on synthetic records. |
| 4. Evaluation and handoff | Offline evaluator, live tests, README, methodology, architecture and this report. | Run Windows suites, PostgreSQL migrations, Maven package, AI tests and dashboard build; review dependencies and record observed limits. |

The deployment dependency order is PostgreSQL → Flyway through Spring → AI processing. The browser uses the authenticated Spring API. Model artifacts stay on the AI worker volume. V6 must be applied before deploying a worker that writes decision history.

## Integrated architecture

```mermaid
flowchart LR
    A[Windows process, USB, clipboard format and screen-app monitors] --> Q[SQLite retry queue]
    C[DPAPI device credential] --> T[Python sender and heartbeat]
    Q --> T
    T -->|Device bearer| B[Spring Boot on 8080]
    B -->|Validate, deduplicate and commit| DB[(PostgreSQL 16)]
    B -->|After-commit event stream| U[React dashboard]
    U -->|Admin JWT| B
    B -->|Scheduled or manual scan, internal key| W[FastAPI worker]
    W <-->|Events, feature windows, decisions and evidence| DB
    W <-->|Versioned forest and fitted preprocessing| F[(Local model volume)]
    DB -->|Through Spring admin API| I[Investigation, notes and exports]
```

### Source changes by milestone

| Milestone | Result |
|---|---|
| Delivery | Batches lock the authenticated credential, reject conflicting device identity and category, validate item structures, normalize event times and project metadata by category. A unique event UUID and transactional writes handle retry. SSE publishes after commit. SQLite removes a batch only after the backend accounts for every item. |
| Features and LOUO | The worker uses closed UTC buckets aligned to the Unix epoch. Each feature row represents one active device window. The live peer comparator excludes every device of the evaluated employee. The offline evaluator supports employee transfer and prospective evaluation with an explicit UTC cutoff. |
| Decisions and alerts | V6 adds a decision-history table, lookup indexes and an optional bounded investigation note. New decisions retain score, reasons, policy, model version, support and scoring time, including windows below the review threshold. Replaying a window reuses its incident. A reviewed incident retains its score and evidence. |
| Investigation UI | The existing dashboard, endpoint inventory, details and activity feed are retained. Analysts can filter alerts, expand peer comparisons, see the effective policy, review the employee queue, add a note on a transition, and export the incident as JSON, CSV or a printable PDF. CSV escapes formula prefixes. The print view inserts text through DOM text properties. |
| Validation | The live regression creates identified synthetic records through real HTTP APIs. It exercises concurrent uploads, invalid/unauthorized requests, training, scheduled scoring, review, report export and stale-review rejection. The agent retry regression retains events across a timeout and incomplete acknowledgement. |

### Measurement and model

The 18 model inputs cover process starts, stops, distinct process names and start rate, USB connections, disconnections and distinct observed volumes, clipboard change counts by format and rate, selected screen-app count and lifecycle events, total events, UTC hour, weekend and after-hours flags. Rates use the window duration. The default bucket is 15 minutes. A count of zero within an observed bucket means the corresponding event was not reported. Missing entire intervals provide no evidence of inactivity. Coverage, polling frequency, employee-to-device mapping and clock quality limit interpretation.

For live LOUO, the default peer group is the employee's current department. Set `PEER_GROUPING=organization` to pool across departments. Search completed, materialized feature windows with the same schema and duration over the 30 days preceding the target start. Require three qualifying active windows per peer and two distinct eligible peers. For each of the four peer features (process starts, USB connections, clipboard changes and selected screen-app lifecycle events), first take each employee's median. Take the median *m* of those employee medians and their median absolute deviation *MAD*. For target observation *x*, compute **z = (x − m) / max(1, 1.4826 × MAD)**. The one-count floor handles ties. An absolute z of 3 or more flags a descriptive deviation. Equal employee weights prevent prolific devices from dominating the center. An insufficient population produces empty deviations. The snapshot records eligible employee count, observation count and lookback boundaries. This threshold has no established population false-positive rate.

The seeded forest uses 100 trees by default. It fits its median imputation and calibration on training data. Ten observed windows are the default minimum for fitting the forest. Live training uses the chosen historical interval and can include previously unrecognized incidents. The active detector scores closed windows beginning at or after its training cutoff. Device, employee and global statistics provide historical context. The live forest can include earlier observations from the same employee. Only the peer comparator and the offline held-out folds carry the employee-exclusion guarantee. Artifacts use the worker's trusted local volume and should be restored with the database.

For a forest decision value *d*, compute *t = (training median − d) / max(0.001, training IQR)* and **forest score = 100 / (1 + exp(0.4 − 2.5t))**. The largest triggered rule contributes 55, 68 or 82 for low, medium or high rule severity. With two signals, the default score is **0.7 × max(rule, forest) + 0.3 × min(rule, forest)**. With one signal, use its score. With neither signal, the score is zero. The worker rounds to two decimal places. Default review, high and critical thresholds are 60, 75 and 90. The separate peer deviations describe context without adding the same evidence twice. Case notes and investigator judgment supply context the telemetry cannot measure.

Deployment settings include `PEER_LOOKBACK_DAYS`, `PEER_MIN_USERS`, `PEER_MIN_WINDOWS`, `PEER_DEVIATION_THRESHOLD`, `RISK_HIGHER_SIGNAL_WEIGHT`, `SCORE_THRESHOLD_SUSPICIOUS`, `SCORE_THRESHOLD_ANOMALOUS` and `SCORE_THRESHOLD_CRITICAL`. Change settings in the deployment environment and recreate the AI container. The dashboard shows the effective settings. Each decision stores a digest and the actual policy snapshot. Earlier alerts can lack a decision snapshot. Historical scores are preserved as recorded, including when late peer observations or department membership changes would yield a different comparison today.

### API guide

The deployed Spring OpenAPI document is available at `/v3/api-docs`, with Swagger UI at `/swagger-ui.html`. All paths below are relative to `/api/v1`. Admin routes require an administrator JWT obtained via `POST /auth/login`.

| Method and path | Purpose |
|---|---|
| POST /agent/enroll, POST /agent/heartbeat | Exchange a one-time invitation for a device credential, then authenticate liveness updates. |
| POST /agent/events/batch | Upload up to 500 events with device authorization. The acknowledgement reports processed and duplicate counts. |
| GET /admin/ai/status, GET /admin/ai/models | Inspect worker health, training state and model versions. |
| POST /admin/ai/models/train, POST /admin/ai/analyze | Train on historical active windows, or scan pending closed windows. Training accepts startDate, endDate and the configured windowSizeMinutes. |
| GET /admin/ai/devices/{id}/behavior, GET /admin/ai/employees/{id}/behavior | Return the entity's historical behavioral profile. |
| GET /admin/ai/decisions | Paginate score history with optional employeeId, zero-based page and size 1–100. Includes normal windows and the as-scored peer population. |
| GET /admin/ai/policy | Read effective non-secret settings, seed and policy ID. |
| GET /admin/ai/anomalies | Paginate alerts. Filters include deviceId, employeeId, status, classification, severity, detector, minScore, startDate and endDate. |
| GET /admin/ai/anomalies/{id}, GET /admin/ai/anomalies/{id}/events | Read the finding and its linked monitoring evidence. |
| GET /admin/ai/risk | Rank each employee by their strongest qualifying, evidence-linked, non-dismissed window over the last seven days. |
| PATCH /admin/ai/anomalies/{id}/review | Send expectedStatus, status and an optional note of up to 1,000 characters. OPEN → INVESTIGATING → CONFIRMED or DISMISSED. A stale expected status returns 409. |
| GET /admin/ai/anomalies/{id}/report | Return one investigation with endpoint, employee, window, score, reasons, model, available policy context, evidence timeline and analyst history. The dashboard exports this payload. |

### Security, migration and field limits

Device identity derives from the authenticated server credential and enrollment association. The agent uses Windows DPAPI and the backend stores credential hashes. The admin dashboard uses JWT, the worker uses a separate shared internal key, and Spring restricts development CORS origins. Database reads use parameter binding or JPA, and sort fields in the alert API are allowlisted. The client validates the entire batch receipt before deleting queued events. The queue has a finite capacity and reports dropped-event counts under prolonged outage. Clipboard data is restricted to a format classification and sequence metadata. A screen application lifecycle event establishes presence only.

For an existing installation, take a PostgreSQL backup and preserve its model volume and secret settings, deploy the new Spring service to apply additive Flyway V6, then deploy the worker and dashboard. The QA work used a separate PostgreSQL volume. No historical observations were rewritten to invent earlier scores or notes. Local development uses HTTP. A remote endpoint rollout needs TLS, access controls on volumes and backups, a retention policy, and field validation. Report notes are analyst-entered text and should contain only information appropriate for the investigation.

## Evaluation and remaining work

The synthetic offline fixture has three employees, six devices and 36 labeled windows. Both protocols hold out the employee across all devices. The cross-sectional run trains on 22 normal windows per fold and tests on 12. The prospective run trains on 14 complete, earlier normal peer windows per fold and tests on five later held-out windows, using 07:00 UTC on 1 January 2025 as the cutoff. The training users determine the imputation, reference statistics and score calibration. Identical output under reordered input and subject exclusion during fitting have regression coverage.

| Synthetic evaluation | TP | TN | FP | FN | Precision | Recall | F1 | False-positive rate | ROC-AUC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Employee held out across the full period | 3 | 21 | 12 | 0 | 0.200 | 1.000 | 0.333 | 0.364 | 0.818 |
| Employee and later time period held out | 3 | 0 | 12 | 0 | 0.200 | 1.000 | 0.333 | 1.000 | 0.000 |

These runs use the fixed test generator and isolate failure modes. In the prospective fold the system flagged every later window and ranked the planted cases below the normal cases. That is poor prospective discrimination even on this small fixture. The locally observed event inventory has no independent incident labels. Operational precision, recall and false-alert rate remain unknown. Reliable field evaluation requires a consented, pseudonymized cohort, independent labels and a prespecified time split. Additional calibration or threshold selection needs separate development data before a fresh final holdout.

During live testing, an isolated process start on another calendar day received a raw forest score of 89.09 and generated an alert. The review policy now requires at least two events for the forest score to influence review priority. The decision retains the raw model score, the observed count and the reason for abstention. Configure `RISK_MIN_EVENTS_FOR_FOREST` to require more support. A qualifying rule can still supply its own evidence. The policy preserves review of repeated USB connections while the regression test prevents an unsupported single-event forest alert. This change did not improve the multi-event prospective fixture metrics in the table.

Read-only inspection of the existing unlabeled database found 539 materialized windows across five attributed employees and six devices. Only 28 windows contained an event. The median event count was zero. The 256 stored historical alerts represented 256 distinct device/time windows with a median alert score of 71.37. Those records include earlier processing policies. The fraction of historical alerts relative to new eligible windows is not a valid performance metric.

### Dependency and privacy review

OSV initially flagged 23 of 153 Java and Python package versions. The backend now uses Spring Boot 3.5.16, springdoc 2.8.17 and updated Jackson, Tomcat, logging, Commons and JDBC libraries. The worker uses FastAPI 0.165.2 and a smaller dependency set. The final inventory found three advisories across two of 132 package versions, both in Spring Framework 6.2.19. The OSV records list fixes in 7.0.9. No application code references EscapedErrors, XsltView or MVC fragment rendering. The event stream sends JSON event DTOs via SseEmitter. This source review does not establish the absence of every transitive path. Track a compatible framework migration and rescan before remote deployment. The dashboard lockfile update cleared the reported follow-redirects advisory. The final npm audit reported zero advisories. [Resolved package findings](evidence/dependency-review.json)

Historical clipboard rows now pass through the read-side projection in Spring and the worker. Separate regression tests insert or supply a synthetic legacy row containing an extraneous text field and check that only the allowed format survives. Ingestion and report tests also check explicit synthetic canaries. The raw historical database was left in place. Archive access and retention remain the installation owner's responsibility.

### Final verification on Windows, 8 December 2026

| Check | Actual result |
|---|---|
| Java build and security/API tests | Maven packaged the Java 21 Spring Boot 3.5.16 JAR. 25 tests passed with zero errors, failures or skips. The tests include historical clipboard redaction, authentication, ingestion and heartbeat expiry. Maven results are under `backend/target/surefire-reports/`. |
| Database and worker | Flyway V1–V6 succeeded on PostgreSQL 16 in the isolated deployment. The final container passed 41 pytest cases, including a real PostgreSQL rollback fixture for incident deduplication and preservation after review. One Starlette test-client deprecation warning remains. |
| Windows agent | 17 unit tests passed. The live Phase 2 run exercised DPAPI enrollment, one-time token reuse rejection, authenticated heartbeat and credential revocation. Phase 3 exercised a controlled Windows process, queue bounds, metadata upload and dashboard API retrieval. USB changes, clipboard changes and screen-app observations also have simulated OS coverage. |
| Dashboard and browser | Vite produced a production bundle. Lint exited successfully with warnings. Headless Edge logged in, opened activity and policy pages, expanded a peer comparison, navigated the mobile drawer at 390 × 844, reviewed an alert, saved JSON and CSV, and produced PDF bytes from the print view. Swagger's live API document returned HTTP 200. |
| End-to-end evidence | Four simultaneous requests carrying the same 12 IDs returned 12 newly stored events and 36 duplicates in 0.743 s of local wall time. On this reused, isolated QA database the training run used 54 earlier windows. The new alert scored 91.89, used six peer observations from two eligible employees and linked four events. A separate ordinary window had a below-threshold decision. The test verified the note, dismissal, stale update rejection, absence of the clipboard canary, and removal from the open risk queue. |

The integration test creates fresh synthetic identities on each run. Aggregate training size, model UUID, alert score and timings can change on a reused QA volume. The offline fixture and fixed split are the reproducible metric benchmark. [Machine-readable integration result](evidence/integration.json) · [Peer comparison screenshot](evidence/synthetic-peer-window.png) · [Exported investigation PDF](evidence/synthetic-investigation.pdf) · [Reproduction commands](EVALUATION.md)

Verification caught an incomplete sender acknowledgement, a browser print conflict, overly broad test selectors for collapsed results and the desktop copy of the mobile menu, and the isolated-process false alert described above. The sender now retains the queue, the print action opens an explicit preview, and browser checks select the intended employee and visible drawer. Maven also encountered a Windows sharing violation while an earlier QA process held its JAR open. Stopping that process allowed packaging to complete. The current QA server runs a copy of the final JAR.

### Next validation milestones

1. Measure per-feature coverage and missed changes on physical removable storage and real clipboard-format transitions. The current Windows tests cover a controlled child process and the unit suite covers injected OS observations.
2. Validate employee-to-device ownership and historical department membership for a representative, authorized field cohort. Re-run both evaluation protocols with independent labels and report per-user false-alert burden. Late peer arrivals and membership changes currently do not replay every historical comparison.
3. Before remote deployment, verify HTTPS, backup restoration with the model volume, operational credential rotation, access and retention policies, and sustained queue/backlog behavior under a workload representative of the site. The local concurrent-upload test measures a small burst only.
