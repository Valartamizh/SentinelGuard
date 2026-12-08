"""
SentinelGuard AI Engine — REST API Routes
Provides endpoints for training, inference, behavioral analytics, anomaly inspection, and health.
"""
from datetime import datetime, timezone
import json
import logging
from typing import List, Optional
from fastapi import APIRouter, HTTPException, Query, Path
from .schemas import (
    HealthResponse,
    AIStatusResponse,
    TrainRequest,
    TrainResponse,
    AnomalyResponse,
    AnomalyEventItem,
    EntityBehaviorProfile,
    ModelItem
)
from ..data.event_repository import EventRepository
from ..services.training_service import TrainingService
from ..services.inference_service import InferenceService
from ..models.model_registry import ModelRegistry

logger = logging.getLogger(__name__)

router = APIRouter()
from ..config import ANALYSIS_POLICY, POLICY_ID


@router.get("/api/v1/ai/policy")
def analysis_policy():
    return {**ANALYSIS_POLICY, "policyId": POLICY_ID}
repository = EventRepository()
registry = ModelRegistry.get_instance()
training_service = TrainingService(repository=repository, registry=registry)
inference_service = InferenceService(repository=repository, registry=registry)


@router.get("/health", response_model=HealthResponse)
def health_check():
    return {
        "status": "UP",
        "service": "SentinelGuard-AI-Engine",
        "version": "1.0.0",
        "timestamp": datetime.now(timezone.utc)
    }


@router.get("/api/v1/ai/status", response_model=AIStatusResponse)
def get_ai_status():
    active_model = repository.get_active_ai_model()
    devices = repository.get_active_devices()

    sufficient_count = 0
    awaiting_count = 0
    for dev in devices:
        b = repository.get_baseline("DEVICE", str(dev["device_id"]))
        if b and b.get("status") == "ACTIVE":
            sufficient_count += 1
        else:
            awaiting_count += 1

    with repository.get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM analysis_checkpoints;")
            total_windows = cur.fetchone()[0]
            cur.execute("SELECT count(*) FROM behavioral_anomalies WHERE classification IN ('ANOMALOUS', 'SUSPICIOUS');")
            total_anomalies = cur.fetchone()[0]

    status_str = "READY" if active_model and active_model.get("status") == "READY" else "NOT_TRAINED"

    return {
        "status": status_str,
        "activeModelVersion": active_model.get("model_version") if active_model else None,
        "algorithm": active_model.get("algorithm", "ISOLATION_FOREST") if active_model else "ISOLATION_FOREST",
        "featureSchemaVersion": active_model.get("feature_schema_version", "v1.0") if active_model else "v1.0",
        "trainingSamples": active_model.get("training_samples", 0) if active_model else 0,
        "trainedAt": active_model.get("trained_at") if active_model else None,
        "totalAnalyzedWindows": total_windows,
        "totalAnomalies": total_anomalies,
        "devicesSufficientHistory": sufficient_count,
        "devicesAwaitingBaseline": awaiting_count
    }


@router.post("/api/v1/ai/train", response_model=TrainResponse)
def trigger_training(req: TrainRequest):
    if req.windowSizeMinutes != training_service.window_size_minutes:
        raise HTTPException(422, "Use the configured analysis window size")
    try:
        result = training_service.execute_training(
            start_time=req.startDate,
            end_time=req.endDate,
            force_retrain=req.forceRetrain
        )
        return {
            "status": result.get("status", "READY"),
            "modelVersion": result.get("model_version"),
            "trainingSamples": result.get("training_samples", 0),
            "message": result.get("message", "Model training executed successfully."),
            "metrics": result.get("metrics", {}),
            "artifactPath": result.get("artifact_path")
        }
    except Exception as e:
        logger.error("Training failed (%s)", type(e).__name__)
        raise HTTPException(status_code=500, detail="Training failed. See AI service logs.")


@router.post("/api/v1/ai/analyze")
def trigger_analysis(limit: int = Query(200, ge=1, le=1000)):
    try:
        results = inference_service.analyze_all_active_windows(limit=limit)
        anomalous_count = sum(1 for r in results if r.get("classification") in ("ANOMALOUS", "SUSPICIOUS"))
        return {
            "status": "COMPLETED",
            "analyzedWindows": len(results),
            "anomaliesDetected": anomalous_count,
            "results": results[:20]  # return top sample
        }
    except Exception as e:
        logger.error("Analysis failed (%s)", type(e).__name__)
        raise HTTPException(status_code=500, detail="Analysis failed. See AI service logs.")


@router.get("/api/v1/ai/anomalies")
def get_anomalies(
    deviceId: Optional[str] = None,
    employeeId: Optional[str] = None,
    classification: Optional[str] = None,
    severity: Optional[str] = None,
    detector: Optional[str] = None,
    minScore: Optional[float] = None,
    page: int = Query(0, ge=0),
    size: int = Query(20, ge=1, le=100)
):
    offset = page * size
    records, total = repository.get_anomalies(
        device_id=deviceId,
        employee_id=employeeId,
        classification=classification,
        severity=severity,
        detector=detector,
        min_score=minScore,
        limit=size,
        offset=offset
    )

    formatted = []
    for r in records:
        reasons_raw = r.get("reasons_json") or []
        if isinstance(reasons_raw, str):
            try:
                reasons_raw = json.loads(reasons_raw)
            except Exception:
                reasons_raw = []

        factors_raw = r.get("contributing_factors") or {}
        if isinstance(factors_raw, str):
            try:
                factors_raw = json.loads(factors_raw)
            except Exception:
                factors_raw = {}

        formatted.append({
            "id": str(r["id"]),
            "deviceId": str(r["device_id"]),
            "deviceCode": r.get("device_code"),
            "hostname": r.get("hostname"),
            "employeeId": str(r["employee_id"]) if r.get("employee_id") else None,
            "employeeCode": r.get("employee_code"),
            "employeeName": r.get("employee_name"),
            "departmentName": r.get("department_name"),
            "windowId": str(r["window_id"]) if r.get("window_id") else None,
            "windowStart": r["window_start"],
            "windowEnd": r["window_end"],
            "anomalyScore": float(r["anomaly_score"]),
            "classification": r["classification"],
            "severity": r["severity"],
            "detector": r["detector"],
            "modelVersion": r.get("model_version"),
            "confidenceStatus": r.get("confidence_status", "SUFFICIENT_DATA"),
            "status": r.get("status", "OPEN"),
            "eventCount": r.get("event_count", 0),
            "reasons": reasons_raw,
            "contributingFactors": factors_raw,
            "detectedAt": r.get("detected_at")
        })

    return {
        "content": formatted,
        "totalElements": total,
        "totalPages": (total + size - 1) // size if total > 0 else 0,
        "page": page,
        "size": size
    }


@router.get("/api/v1/ai/anomalies/{anomaly_id}")
def get_anomaly_details(anomaly_id: str = Path(...)):
    r = repository.get_anomaly_by_id(anomaly_id)
    if not r:
        raise HTTPException(status_code=404, detail=f"Anomaly '{anomaly_id}' not found")

    reasons_raw = r.get("reasons_json") or []
    if isinstance(reasons_raw, str):
        try:
            reasons_raw = json.loads(reasons_raw)
        except Exception:
            reasons_raw = []

    factors_raw = r.get("contributing_factors") or {}
    if isinstance(factors_raw, str):
        try:
            factors_raw = json.loads(factors_raw)
        except Exception:
            factors_raw = {}

    return {
        "id": str(r["id"]),
        "deviceId": str(r["device_id"]),
        "deviceCode": r.get("device_code"),
        "hostname": r.get("hostname"),
        "employeeId": str(r["employee_id"]) if r.get("employee_id") else None,
        "employeeCode": r.get("employee_code"),
        "employeeName": r.get("employee_name"),
        "departmentName": r.get("department_name"),
        "windowId": str(r["window_id"]) if r.get("window_id") else None,
        "windowStart": r["window_start"],
        "windowEnd": r["window_end"],
        "anomalyScore": float(r["anomaly_score"]),
        "classification": r["classification"],
        "severity": r["severity"],
        "detector": r["detector"],
        "modelVersion": r.get("model_version"),
        "confidenceStatus": r.get("confidence_status", "SUFFICIENT_DATA"),
        "status": r.get("status", "OPEN"),
        "eventCount": r.get("event_count", 0),
        "reasons": reasons_raw,
        "contributingFactors": factors_raw,
        "detectedAt": r.get("detected_at")
    }


@router.get("/api/v1/ai/anomalies/{anomaly_id}/events")
def get_anomaly_source_events(anomaly_id: str = Path(...), limit: int = Query(50, ge=1, le=200)):
    events = repository.get_anomaly_events(anomaly_id, limit=limit)
    formatted = []
    for ev in events:
        details = ev.get("details_json") or {}
        if isinstance(details, str):
            try:
                details = json.loads(details)
            except Exception:
                details = {}

        # Old rows predate the ingestion allowlist. Expose only metadata on read.
        if not isinstance(details, dict):
            details = {}
        if ev["category"] == "CLIPBOARD":
            fmt, seq = details.get("formatCategory"), details.get("sequenceNumber")
            details = {}
            if fmt in ("TEXT", "FILES", "IMAGE", "GENERIC", "UNKNOWN", "OTHER_DATA"):
                details["formatCategory"] = fmt
            if type(seq) is int:
                details["sequenceNumber"] = seq
        else:
            fields = {"PROCESS": ("processName", "pid", "ppid", "createTime"),
                      "USB": ("driveLetter", "mountPoint", "filesystem", "deviceCategory", "deviceDisplayName"),
                      "SCREEN_RECORDING": ("processName", "applicationName", "pid"),
                      "SCREEN_SHARING": ("processName", "applicationName", "pid")}.get(ev["category"], ())
            details = {key: details[key] for key in fields if key in details and
                       (type(details[key]) in (int, float) or isinstance(details[key], str) and len(details[key]) <= 128)}
            if ev["category"] in ("SCREEN_RECORDING", "SCREEN_SHARING"):
                details["activeCaptureConfirmed"] = False
        formatted.append({
            "id": str(ev["id"]),
            "eventUuid": str(ev["event_uuid"]),
            "eventType": ev["event_type"],
            "category": ev["category"],
            "severity": ev["severity"],
            "occurredAt": ev["occurred_at"],
            "source": ev.get("source", "WINDOWS_AGENT"),
            "details": details
        })
    return formatted


@router.get("/api/v1/ai/devices/{device_id}/behavior", response_model=EntityBehaviorProfile)
def get_device_behavior(device_id: str = Path(...)):
    dev = repository.get_device_by_id(device_id)
    if not dev:
        raise HTTPException(status_code=404, detail=f"Device '{device_id}' not found")

    baseline = repository.get_baseline("DEVICE", device_id)
    recent_windows = repository.get_feature_windows_for_device(device_id, limit=1)
    recent_features = recent_windows[0]["features_json"] if recent_windows else {}
    if isinstance(recent_features, str):
        recent_features = json.loads(recent_features)

    anomalies, _ = repository.get_anomalies(device_id=device_id, limit=5)

    formatted_anomalies = []
    for a in anomalies:
        reasons_raw = a.get("reasons_json") or []
        if isinstance(reasons_raw, str):
            reasons_raw = json.loads(reasons_raw)
        formatted_anomalies.append({
            "id": str(a["id"]),
            "deviceId": str(a["device_id"]),
            "deviceCode": a.get("device_code"),
            "hostname": a.get("hostname"),
            "windowStart": a["window_start"],
            "windowEnd": a["window_end"],
            "anomalyScore": float(a["anomaly_score"]),
            "classification": a["classification"],
            "severity": a["severity"],
            "detector": a["detector"],
            "confidenceStatus": a.get("confidence_status", "SUFFICIENT_DATA"),
            "reasons": reasons_raw,
            "detectedAt": a.get("detected_at")
        })

    metrics = baseline.get("metrics_json", {}) if baseline else {}
    if isinstance(metrics, str):
        metrics = json.loads(metrics)

    return {
        "entityType": "DEVICE",
        "entityId": device_id,
        "entityName": dev.get("hostname"),
        "code": dev.get("device_code"),
        "confidenceStatus": baseline.get("status", "INSUFFICIENT_DATA") if baseline else "INSUFFICIENT_DATA",
        "sampleCount": baseline.get("sample_count", 0) if baseline else 0,
        "calculatedAt": baseline.get("calculated_at") if baseline else None,
        "baselineMetrics": metrics,
        "recentFeatures": recent_features,
        "recentAnomalies": formatted_anomalies
    }


@router.get("/api/v1/ai/employees/{employee_id}/behavior", response_model=EntityBehaviorProfile)
def get_employee_behavior(employee_id: str = Path(...)):
    emp = repository.get_employee_by_id(employee_id)
    if not emp:
        raise HTTPException(status_code=404, detail=f"Employee '{employee_id}' not found")

    baseline = repository.get_baseline("EMPLOYEE", employee_id)
    if not baseline:
        baseline = repository.get_baseline("GLOBAL", None)

    anomalies, _ = repository.get_anomalies(employee_id=employee_id, limit=5)

    formatted_anomalies = []
    for a in anomalies:
        reasons_raw = a.get("reasons_json") or []
        if isinstance(reasons_raw, str):
            reasons_raw = json.loads(reasons_raw)
        formatted_anomalies.append({
            "id": str(a["id"]),
            "deviceId": str(a["device_id"]),
            "employeeId": str(a["employee_id"]) if a.get("employee_id") else None,
            "windowStart": a["window_start"],
            "windowEnd": a["window_end"],
            "anomalyScore": float(a["anomaly_score"]),
            "classification": a["classification"],
            "severity": a["severity"],
            "detector": a["detector"],
            "confidenceStatus": a.get("confidence_status", "SUFFICIENT_DATA"),
            "reasons": reasons_raw,
            "detectedAt": a.get("detected_at")
        })

    metrics = baseline.get("metrics_json", {}) if baseline else {}
    if isinstance(metrics, str):
        metrics = json.loads(metrics)

    return {
        "entityType": "EMPLOYEE",
        "entityId": employee_id,
        "entityName": emp.get("employee_name"),
        "code": emp.get("employee_code"),
        "confidenceStatus": baseline.get("status", "INSUFFICIENT_DATA") if baseline else "INSUFFICIENT_DATA",
        "sampleCount": baseline.get("sample_count", 0) if baseline else 0,
        "calculatedAt": baseline.get("calculated_at") if baseline else None,
        "baselineMetrics": metrics,
        "recentFeatures": {},
        "recentAnomalies": formatted_anomalies
    }


@router.get("/api/v1/ai/models", response_model=List[ModelItem])
def get_models():
    models = repository.get_all_ai_models()
    formatted = []
    for m in models:
        metrics = m.get("metrics_json") or {}
        if isinstance(metrics, str):
            try:
                metrics = json.loads(metrics)
            except Exception:
                metrics = {}

        formatted.append({
            "id": str(m["id"]),
            "modelVersion": m["model_version"],
            "algorithm": m["algorithm"],
            "status": m["status"],
            "featureSchemaVersion": m["feature_schema_version"],
            "trainingSamples": m["training_samples"],
            "trainingWindowStart": m.get("training_window_start"),
            "trainingWindowEnd": m.get("training_window_end"),
            "metrics": metrics,
            "artifactPath": m.get("artifact_path"),
            "isActive": m.get("is_active", False),
            "createdAt": m["created_at"],
            "trainedAt": m.get("trained_at")
        })
    return formatted
