# Windows setup

Start with the [root quick start](../README.md#run-locally-on-windows). It contains the PowerShell commands for creating local settings, starting PostgreSQL and the AI worker, running Spring Boot and React, and enrolling the Windows agent.

## Existing installations

Preserve the root `.env`, PostgreSQL volume and model-artifact volume. The environment initializer fills missing keys. An existing PostgreSQL volume retains its original database password, and an existing admin account retains its password hash. If the expected credentials no longer work, recover them through the installation owner. Do not reset a populated database to run a demonstration.

1. Back up the PostgreSQL database before an upgrade and retain a copy of the corresponding model volume.
2. Start PostgreSQL, then Spring. Flyway applies pending migrations. The health endpoint is `http://localhost:8080/api/v1/health`. The V6 migration adds score history, indexes and an optional review note.
3. Start the current AI image and open the dashboard at `http://localhost:5173`. Check Settings and the current model status before triggering a scan.
4. Leave an enrolled endpoint's DPAPI identity in its original Windows user context. Run `python -m src.main status` from the agent directory with its virtual environment active.

## Demonstration and testing

The [evaluation guide](EVALUATION.md) uses a separate Compose project, ports and database volume. Synthetic test enrollment, scheduled scans, analyst decisions and report export all run through the normal APIs. The [implementation report](IMPLEMENTATION_REPORT.md) records verified behavior and known limitations.
