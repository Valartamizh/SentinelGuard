"""
SentinelGuard AI Behavioral Analysis Engine — Configuration
Manages environment variables, database connection settings, model hyper-parameters,
and detection thresholds.
"""
import os
from pathlib import Path

# Base Paths
BASE_DIR = Path(__file__).resolve().parent.parent
ARTIFACTS_DIR = Path(os.getenv("AI_ARTIFACTS_DIR", BASE_DIR / "artifacts"))
ARTIFACTS_DIR.mkdir(parents=True, exist_ok=True)

# Service Configuration
HOST = os.getenv("AI_ENGINE_HOST", "0.0.0.0")
PORT = int(os.getenv("AI_ENGINE_PORT", "8001"))
SERVICE_NAME = "SentinelGuard-AI-Engine"
SERVICE_VERSION = "1.0.0"

# Internal Security
INTERNAL_API_KEY = os.getenv("AI_ENGINE_API_KEY", "")

# Database Settings (PostgreSQL 16)
DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "5432"))
DB_NAME = os.getenv("DB_NAME", "sentinelguard")
DB_USER = os.getenv("DB_USER", "sentinelguard")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")

DATABASE_URL = os.getenv(
    "DATABASE_URL",
    f"postgresql+psycopg2://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
)

# Behavioral Analysis Parameters
DEFAULT_WINDOW_SIZE_MINUTES = int(os.getenv("DEFAULT_WINDOW_SIZE_MINUTES", "15"))
SUPPORTED_WINDOW_SIZES = [5, 15, 60, 1440]
FEATURE_SCHEMA_VERSION = "v1.0"

# Cold-Start & Sufficiency Thresholds
MIN_SAMPLES_FOR_LIMITED_HISTORY = int(os.getenv("MIN_SAMPLES_LIMITED", "3"))
MIN_SAMPLES_FOR_SUFFICIENT_BASELINE = int(os.getenv("MIN_SAMPLES_SUFFICIENT", "8"))
MIN_SAMPLES_FOR_ISOLATION_FOREST = int(os.getenv("MIN_SAMPLES_ML", "10"))

# Anomaly Scoring & Classification Thresholds (0-100 scale)
SCORE_THRESHOLD_SUSPICIOUS = float(os.getenv("SCORE_THRESHOLD_SUSPICIOUS", "60.0"))
SCORE_THRESHOLD_ANOMALOUS = float(os.getenv("SCORE_THRESHOLD_ANOMALOUS", "75.0"))
SCORE_THRESHOLD_CRITICAL = float(os.getenv("SCORE_THRESHOLD_CRITICAL", "90.0"))

# Isolation Forest Hyperparameters
IF_N_ESTIMATORS = int(os.getenv("IF_N_ESTIMATORS", "100"))
IF_RANDOM_STATE = 42
IF_CONTAMINATION = "auto"

# Public policy fields only; the same snapshot accompanies each scored window.
import hashlib
import json
import math

ANALYSIS_POLICY = {
    "version": "review-v3", "grouping": os.getenv("PEER_GROUPING", "department").lower(),
    "forestMinEventsPerWindow": int(os.getenv("RISK_MIN_EVENTS_FOR_FOREST", "2")),
    "lookbackDays": int(os.getenv("PEER_LOOKBACK_DAYS", "30")),
    "minPeers": int(os.getenv("PEER_MIN_USERS", "2")),
    "minWindowsPerPeer": int(os.getenv("PEER_MIN_WINDOWS", "3")),
    "deviationThreshold": float(os.getenv("PEER_DEVIATION_THRESHOLD", "3")),
    "higherSignalWeight": float(os.getenv("RISK_HIGHER_SIGNAL_WEIGHT", "0.7")),
    "reviewThreshold": SCORE_THRESHOLD_SUSPICIOUS, "highThreshold": SCORE_THRESHOLD_ANOMALOUS,
    "criticalThreshold": SCORE_THRESHOLD_CRITICAL, "windowMinutes": DEFAULT_WINDOW_SIZE_MINUTES,
    "seed": IF_RANDOM_STATE, "schema": FEATURE_SCHEMA_VERSION,
}
if (ANALYSIS_POLICY["grouping"] not in ("department", "organization") or ANALYSIS_POLICY["forestMinEventsPerWindow"] < 2 or
        not 1 <= ANALYSIS_POLICY["lookbackDays"] <= 365 or ANALYSIS_POLICY["minPeers"] < 2 or
        ANALYSIS_POLICY["minWindowsPerPeer"] < 1 or not 0.5 <= ANALYSIS_POLICY["higherSignalWeight"] <= 1 or
        not math.isfinite(ANALYSIS_POLICY["deviationThreshold"]) or ANALYSIS_POLICY["deviationThreshold"] <= 0 or
        not 0 < SCORE_THRESHOLD_SUSPICIOUS < SCORE_THRESHOLD_ANOMALOUS < SCORE_THRESHOLD_CRITICAL <= 100):
    raise ValueError("Invalid peer or risk policy configuration")
POLICY_ID = hashlib.sha256(json.dumps(ANALYSIS_POLICY, sort_keys=True).encode()).hexdigest()[:16]
