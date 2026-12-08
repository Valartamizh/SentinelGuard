# Evaluation and incident review

## Offline LOUO

For the current system, dataset inventory, score policy and completed verification runs see the [implementation report](IMPLEMENTATION_REPORT.md). The historical run below predates V6. The current evaluator supports two protocols. The default measures employee transfer over the supplied period. For a prospective assessment, also pass `--cutoff 2025-01-01T07:00:00Z` (replace this with the prespecified UTC boundary for your own data). For every fold it fits only complete earlier windows of other employees and evaluates only the target employee's later windows. Both protocols fit their own preprocessing and calibration per fold. Fix the grouping, cutoff and threshold before evaluation.

Supply a UTF-8 JSON Lines file with one row per observed 15-minute device window. Use stable pseudonymous strings for `employee_id` and `device_id`, an offset-aware ISO `window_start`, and an independently established integer `label` (0 normal, 1 incident). Put all 18 finite, nonnegative measurements in `features_json`, using the names in `ai-engine/src/features/feature_schema.py`. Derive each row from one device's events in the half-open UTC interval. Do not normalize across users or derive labels from this detector. Ambiguous ownership, duplicate buckets, missing labels and incompatible features fail validation.

From the root, with Docker Desktop running and local settings initialized:

```powershell
docker compose build ai-engine
$dataset = (Resolve-Path .\labeled-windows.jsonl).Path
docker compose run --rm --no-deps -v "${dataset}:/input/windows.jsonl:ro" ai-engine python -m src.evaluate /input/windows.jsonl
```

Each employee is held out once with all their devices. Only normal active windows from other employees fit the forest, preprocessing, score calibration and global baseline. All held-out windows are scored at the configured threshold. This measures transfer to unseen employees across the supplied period. A prospective evaluation requires a time-separated cohort. The JSON report records the dataset digest, seed, library version, per-window predictions, confusion counts, pooled metrics and unweighted user means. Undefined denominators appear as null. Macro metrics report how many folds had a defined value. Any underpowered fold fails the evaluation.

The tests generate 36 synthetic windows across three employees with two devices each. They check fit inputs, prediction replay, and the command-line report. The checkout contains no independently labeled operational dataset. Operational precision, recall and false-alert burden remain unmeasured.

### Observed verification results, 2026-12-08

With the shipped settings each fold fitted 22 normal windows from two employees and scored 12 windows from the third employee. Each produced one true positive, seven true negatives, four false positives and zero false negatives. Pooled precision was 0.20, recall 1.00, and F1 0.333. The 12 false positives among 33 synthetic normal windows make the alert burden visible even on this small fixture. Keep an independently labeled cohort untouched for the next assessment. Tune any proposed threshold using only inner training splits.

The clean PostgreSQL 16 run applied migrations V1–V5. The Java suite passed 24 tests, the AI suite passed 36, and the Windows agent suite passed 16. The live Windows checks exercised DPAPI, token reuse rejection, revocation, process observation, queueing and upload. The scheduled full-stack test trained on 12 earlier windows, emitted one alert with four evidence events, and verified the employee risk queue, dashboard review, dismissal, report download and stale-write conflict. Recreating the AI container and replaying the persisted window reproduced its stored 74.16 score. The React production build succeeded. Frontend lint and dependency deprecation warnings remain.

## Live decisions

Spring schedules analysis every 60 seconds. Set `ANALYSIS_ENABLED=false` to use the dashboard's manual trigger alone. The worker processes closed UTC windows with activity. With a trained model it scores windows starting at or after the end of that model's training history. Checkpoints track event count and model version so late events can trigger another pass. Fitting uses activity windows. Retrain existing installations after upgrading the feature extractor.

A score is a window review priority on a 0–100 scale. The forest score is relative to its training distribution. Rules contribute 55, 68 or 82 according to the highest severity. With both signals the larger contributes 70% and the smaller 30%. The default alert threshold is 60. Alerts open automatically. The risk queue shows the strongest qualifying window per employee over seven days, counts distinct windows with linked evidence, and excludes dismissed findings. Analysts move an alert from open to investigating, then confirm or dismiss it. Reports include the actor, transitions, observed values, model version and supporting event IDs. An observed app, USB connection or clipboard format cannot establish malicious intent.

## Repeat the full-stack test on Windows

Use separate terminals from the project root. The prerequisites are Docker Desktop, Java 21, Node 22.12+ and Python 3.12+ for the Windows agent. The helper fills missing settings. The following commands create synthetic personnel and train a model in a dedicated Compose project.

```powershell
py initialize_local_env.py
$env:COMPOSE_PROJECT_NAME='sgverify'
$env:POSTGRES_HOST_PORT='15432'
$env:AI_HOST_PORT='18002'
docker compose up -d --build
```

In the backend terminal:

```powershell
$env:SPRING_DATASOURCE_URL='jdbc:postgresql://127.0.0.1:15432/sentinelguard'
$env:AI_ENGINE_URL='http://127.0.0.1:18002'
$env:SERVER_PORT='18082'
cd backend
.\mvnw.cmd spring-boot:run
```

In the dashboard terminal:

```powershell
cd dashboard
$env:VITE_API_URL='http://127.0.0.1:18082/api/v1'
npm.cmd ci
npm.cmd run dev -- --host 127.0.0.1 --port 15174 --strictPort
```

In the test terminal, after the backend health endpoint returns UP:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r agent\requirements.txt playwright
$env:ADMIN_PASSWORD=((Get-Content .env | Where-Object { $_ -like 'ADMIN_PASSWORD=*' }) -split '=',2)[1]
$env:SENTINEL_BACKEND_URL='http://127.0.0.1:18082'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe test_e2e_phase2.py
.\.venv\Scripts\python.exe test_e2e_phase3.py
.\.venv\Scripts\python.exe tests\live_stack.py --test-backend $env:SENTINEL_BACKEND_URL --dashboard http://127.0.0.1:15174 --scheduled
docker exec sgverify-ai-engine python -m pytest -q
Push-Location agent
..\.venv\Scripts\python.exe -m unittest discover -s tests
Pop-Location
Push-Location backend
.\mvnw.cmd test
Pop-Location
```

The browser test uses installed Microsoft Edge and checks the downloaded report. The Windows monitoring test uses a real temporary child process and an injected clipboard metadata event, with temporary identity and queue files. Physical USB attachment and real clipboard-format transitions are outside this test. Stop Java and Vite with Ctrl+C. Run `docker compose down` in the sgverify Compose terminal to stop its containers and retain their volumes.

Pass `--evidence docs/evidence` to the browser test to save the synthetic comparison screenshot, actual report PDF and machine-readable summary. Use a different directory to preserve an earlier run.

### Reproduce the demonstration metrics

Run this from the root against the built Docker image. The three employees, six devices and labels come from the deterministic test fixture in `ai-engine/tests/test_evaluation.py`. Each scored row represents 15 minutes. The report prints pooled confusion counts, precision, recall, F1, false-positive rate and ROC-AUC. These labels describe fixture construction only.

```powershell
docker compose run --rm --no-deps ai-engine python -c "import runpy; from src.evaluate import evaluate; samples=runpy.run_path('tests/test_evaluation.py')['samples']; print(evaluate(samples())['pooled']); print(evaluate(samples(), cutoff='2025-01-01T07:00:00Z')['pooled'])"
```

### Repeat the dependency review

From the project root, use the Python environment containing the agent dependencies. The following commands submit only resolved package names and versions to OSV and the dashboard package inventory to the npm registry. The Java inventory excludes test scope. The worker check includes its installed test and build tools.

```powershell
Push-Location backend
.\mvnw.cmd dependency:list '-DincludeScope=runtime' '-DoutputFile=target/qa-runtime-dependencies.txt'
Pop-Location
.\.venv\Scripts\python.exe tests\audit_dependencies.py --maven-list backend\target\qa-runtime-dependencies.txt --ai-container sgverify-ai-engine --output docs\evidence\dependency-review.json
Push-Location dashboard
npm.cmd audit
Pop-Location
```
