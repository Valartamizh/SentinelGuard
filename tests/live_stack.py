"""Exercise an isolated local deployment using synthetic events and the Windows agent client."""
import argparse
from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import sys
import time
import uuid

import requests
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "agent"))
from src.api_client import ApiClient


def run(base, dashboard=None, scheduled=False, evidence_dir=None):
    base = base.rstrip("/")
    api = base + "/api/v1"
    password = os.environ["ADMIN_PASSWORD"]
    admin = requests.Session()
    def call(method, path, **options):
        response = admin.request(method, api + path, timeout=45, **options)
        response.raise_for_status()
        return response.json()

    assert requests.get(api + "/admin/ai/status", timeout=5).status_code == 401
    login = call("POST", "/auth/login", json={"username": "admin", "password": password})
    admin.headers["Authorization"] = "Bearer " + login["token"]
    run_id = uuid.uuid4().hex[:12]
    dept = call("POST", "/admin/departments", json={"name": "Test-" + run_id})
    emp = call("POST", "/admin/employees", json={"employeeCode": run_id, "fullName": "Synthetic " + run_id,
                                                "departmentId": dept["id"], "status": "ACTIVE"})
    token = call("POST", "/admin/enrollment-tokens", json={"employeeId": emp["id"]})
    client = ApiClient(base)
    device = client.enroll(token["enrollmentToken"], {"hostname": "test-" + run_id, "operatingSystem": "Windows",
                                                      "osVersion": "test", "agentVersion": "1.0.0"})
    cred = device["deviceCredential"]
    client.send_heartbeat(device["deviceId"], cred, "1.0.0")
    start = datetime.now(timezone.utc).replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=2)
    cutoff = start + timedelta(hours=3)
    def event(at, category, kind, details):
        return {"eventId": str(uuid.uuid4()), "eventType": kind, "category": category, "severity": "INFO",
                "occurredAt": at.isoformat(), "details": details}
    normal = [event(start + timedelta(minutes=15*i), "PROCESS", "PROCESS_STARTED", {"processName": "editor.exe"})
              for i in range(12)]
    def upload(_):
        return ApiClient(base).send_event_batch(cred, {"events": normal})
    upload_start = time.perf_counter()
    with ThreadPoolExecutor(max_workers=4) as pool:
        receipts = list(pool.map(upload, range(4)))
    upload_seconds = time.perf_counter() - upload_start
    assert sum(r["processedCount"] for r in receipts) == 12
    assert sum(r["duplicateCount"] for r in receipts) == 36
    for n in range(2):
        peer = call("POST", "/admin/employees", json={"employeeCode": f"DEMO-{run_id}-{n}",
                    "fullName": f"Synthetic peer {n}", "departmentId": dept["id"], "status": "ACTIVE"})
        invitation = call("POST", "/admin/enrollment-tokens", json={"employeeId": peer["id"]})
        endpoint = client.enroll(invitation["enrollmentToken"], {"hostname": f"synthetic-{n}", "operatingSystem": "Windows",
                                "osVersion": "test", "agentVersion": "1.0.0"})
        sample = [event(start + timedelta(minutes=15*i), "PROCESS", "PROCESS_STARTED", {"processName":"editor.exe"})
                  for i in range(3)]
        assert client.send_event_batch(endpoint["deviceCredential"], {"events":sample})["processedCount"] == 3
    headers = {"Authorization":"Bearer " + cred}
    mismatch = requests.post(api + "/agent/events/batch", headers=headers, timeout=5,
                             json={"events":[{**normal[0], "deviceId":endpoint["deviceId"]}]})
    assert mismatch.status_code == 401
    assert requests.post(api + "/agent/events/batch", headers=headers, json={"events":[None]}, timeout=5).status_code == 400
    malformed = {**normal[0], "occurredAt": "invalid-time"}
    assert requests.post(api + "/agent/events/batch", headers=headers, json={"events":[malformed]}, timeout=5).status_code == 400
    assert requests.get(api + "/admin/ai/decisions", headers=headers, timeout=5).status_code == 401
    train = call("POST", "/admin/ai/models/train", json={"startDate": start.replace(tzinfo=None).isoformat(),
                 "endDate": cutoff.replace(tzinfo=None).isoformat(), "forceRetrain": True, "windowSizeMinutes": 15})
    assert train["status"] == "READY", train.get("message")
    later = start + timedelta(days=1, hours=1)
    assert client.send_event_batch(cred, {"events":[event(later, "PROCESS", "PROCESS_STARTED", {"processName":"editor.exe"})]})["processedCount"] == 1
    test = [event(cutoff, "USB", "USB_CONNECTED", {"driveLetter": "E:"}) for _ in range(3)]
    test.append(event(cutoff, "CLIPBOARD", "CLIPBOARD_CHANGED", {"formatCategory": "TEXT", "rawText": "test-canary"}))
    assert client.send_event_batch(cred, {"events": test})["processedCount"] == 4
    assert client.send_event_batch(cred, {"events": test})["duplicateCount"] == 4
    if scheduled:
        deadline = time.monotonic() + 75
        while not call("GET", "/admin/ai/anomalies", params={"deviceId": device["deviceId"]})["content"]:
            if time.monotonic() > deadline:
                raise AssertionError("Scheduled analysis did not open an alert within 75 seconds")
            time.sleep(1)
    else:
        scan = call("POST", "/admin/ai/analyze")
        assert scan["status"] == "COMPLETED", scan
    alerts = call("GET", "/admin/ai/anomalies", params={"deviceId": device["deviceId"]})["content"]
    assert len(alerts) == 1, alerts
    alert = alerts[0]
    risk, = [row for row in call("GET", "/admin/ai/risk") if row["employeeId"] == emp["id"]]
    assert risk["alertId"] == alert["id"] and risk["score"] == alert["anomalyScore"] and risk["windows"] == 1
    assert alert["modelVersion"] == train["modelVersion"]
    assert alert["windowStart"] == cutoff.replace(tzinfo=None).isoformat()
    assert any(r["feature"] == "usb_connect_count" and r["observedValue"] == 3 for r in alert["reasons"])
    decisions = call("GET", "/admin/ai/decisions", params={"employeeId":emp["id"]})
    decision = next(d for d in decisions if d["windowStart"] == alert["windowStart"] and d["modelVersion"] == train["modelVersion"])
    assert any(d["score"] < 60 and d["modelVersion"] == train["modelVersion"] for d in decisions)
    assert decision["peer"]["peerCount"] == 2 and decision["peer"]["windowCount"] == 6
    assert any(f["feature"] == "usb_connect_count" and f["unusual"] for f in decision["peer"]["features"])
    assert decision["policyId"] == call("GET", "/admin/ai/policy")["policyId"]
    path = "/admin/ai/anomalies/" + alert["id"]
    evidence = call("GET", path + "/events")
    assert {e["eventUuid"] for e in evidence} == {e["eventId"] for e in test}
    assert "test-canary" not in json.dumps(evidence)
    assert call("POST", "/admin/ai/analyze")["analyzedWindows"] == 0
    if dashboard:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as pw:
            browser = pw.chromium.launch(channel="msedge", headless=True)
            page = browser.new_page()
            page.goto(dashboard)
            page.locator("#admin-username-input").fill("admin")
            page.locator("#admin-password-input").fill(password)
            page.locator("#admin-login-submit").click()
            page.get_by_text("Endpoint Activity", exact=True).first.click()
            page.get_by_text("LIVE STREAM", exact=True).wait_for()
            page.get_by_text("LOUO Analysis", exact=True).first.click()
            page.get_by_label("Employee", exact=True).select_option(emp["id"])
            panel = page.locator("details").filter(has=page.locator("summary").filter(has_text=alert["windowStart"])).first
            panel.locator("summary").click()
            panel.get_by_text('2 eligible peers', exact=False).wait_for()
            if evidence_dir:
                evidence_dir.mkdir(parents=True, exist_ok=True)
                panel.screenshot(path=evidence_dir / "synthetic-peer-window.png")
            page.get_by_text("Settings", exact=True).first.click()
            page.get_by_text(decision["policyId"], exact=True).wait_for()
            page.set_viewport_size({"width":390, "height":844})
            page.get_by_role("button", name="Open navigation menu").click()
            page.get_by_role("dialog").get_by_text("LOUO Analysis", exact=True).click()
            page.get_by_role("heading", name="LOUO peer analysis").wait_for()
            assert page.locator("main").evaluate("el => el.scrollWidth <= el.clientWidth")
            page.set_viewport_size({"width":1280, "height":800})
            page.get_by_text("Risk Analysis", exact=True).first.click()
            page.get_by_role("row").filter(has_text=run_id).get_by_text("Inspect alert").click()
            page.get_by_label("Investigation note").fill("Synthetic fixture investigation")
            page.get_by_role("button", name="Start investigation").click()
            page.get_by_role("button", name="Dismiss finding").click()
            page.get_by_text("Incident review · DISMISSED").wait_for()
            with page.expect_download() as download:
                page.get_by_role("button", name="Download report").click()
            report = json.loads(download.value.path().read_text(encoding="utf-8"))
            with page.expect_download() as csv_download:
                page.get_by_role("button", name="Export CSV").click()
            assert 'USB_CONNECTED' in csv_download.value.path().read_text(encoding="utf-8")
            with page.expect_popup() as popup:
                page.get_by_role("button", name="Print / Save PDF").click()
            printable = popup.value
            printable.get_by_role("heading", name="SentinelGuard incident report").wait_for()
            pdf = printable.pdf()
            assert pdf.startswith(b"%PDF-")
            if evidence_dir:
                (evidence_dir / "synthetic-investigation.pdf").write_bytes(pdf)
            assert report["history"][0]["note"] == "Synthetic fixture investigation"
            browser.close()
    else:
        for before, after in [("OPEN", "INVESTIGATING"), ("INVESTIGATING", "DISMISSED")]:
            call("PATCH", path + "/review", json={"expectedStatus": before, "status": after})
        report = call("GET", path + "/report")
    stale = admin.patch(api + path + "/review", json={"expectedStatus": "OPEN", "status": "INVESTIGATING"}, timeout=5)
    assert stale.status_code == 409
    assert all(row["employeeId"] != emp["id"] for row in call("GET", "/admin/ai/risk"))
    assert report["alert"]["status"] == "DISMISSED"
    assert report["decision"]["policyId"] == decision["policyId"] and len(report["events"]) == 4
    filtered = call("GET", "/admin/ai/anomalies", params={"deviceId":device["deviceId"], "status":"OPEN"})
    assert filtered["totalElements"] == 0
    assert len(report["evidenceEventIds"]) == 4
    assert [h["status"] for h in report["history"]] == ["INVESTIGATING", "DISMISSED"]
    if evidence_dir:
        evidence_dir.mkdir(parents=True, exist_ok=True)
        summary = {"dataset":"synthetic QA fixture", "completedUtc":datetime.now(timezone.utc).isoformat(),
                   "scheduled":scheduled, "browser":bool(dashboard), "trainingWindows":train["trainingSamples"],
                   "concurrentRequests":4, "newEvents":12, "duplicateReceipts":36,
                   "concurrentUploadWallSeconds":round(upload_seconds, 3), "alertScore":alert["anomalyScore"],
                   "peerEmployees":decision["peer"]["peerCount"], "peerWindows":decision["peer"]["windowCount"],
                   "policyId":decision["policyId"], "reportEvents":len(report["events"]),
                   "reviewHistory":[h["status"] for h in report["history"]], "finalStatus":report["alert"]["status"]}
        (evidence_dir / "integration.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    print(f"Passed enrollment, heartbeat, ingest, training, post-cutoff scoring, privacy, evidence, retry and review. "
          f"Training windows={train['trainingSamples']}, test alert score={alert['anomalyScore']}, browser={bool(dashboard)}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--test-backend", required=True, help="Disposable backend URL; this test trains its active model")
    parser.add_argument("--dashboard", help="Optional Vite URL configured for the same backend")
    parser.add_argument("--scheduled", action="store_true", help="Wait for the scheduled scan to create the alert")
    parser.add_argument("--evidence", type=Path, help="Save the current synthetic peer comparison and investigation report")
    args = parser.parse_args()
    run(args.test_backend, args.dashboard, args.scheduled, args.evidence)
