"""
SentinelGuard AI Engine — Pydantic Schemas
Defines request and response data contracts for the AI REST API.
"""
from datetime import datetime
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "UP"
    service: str = "SentinelGuard-AI-Engine"
    version: str = "1.0.0"
    timestamp: datetime


class AIStatusResponse(BaseModel):
    status: str
    activeModelVersion: Optional[str] = None
    algorithm: str = "ISOLATION_FOREST"
    featureSchemaVersion: str = "v1.0"
    trainingSamples: int = 0
    trainedAt: Optional[datetime] = None
    totalAnalyzedWindows: int = 0
    totalAnomalies: int = 0
    devicesSufficientHistory: int = 0
    devicesAwaitingBaseline: int = 0


class TrainRequest(BaseModel):
    forceRetrain: bool = False
    windowSizeMinutes: int = 15
    startDate: Optional[datetime] = None
    endDate: Optional[datetime] = None


class TrainResponse(BaseModel):
    status: str
    modelVersion: Optional[str] = None
    trainingSamples: int = 0
    message: str = "Training completed"
    metrics: Dict[str, Any] = {}
    artifactPath: Optional[str] = None


class ReasonItem(BaseModel):
    type: str = "STATISTICAL_DEVIATION"
    feature: str
    observedValue: float
    baselineValue: Optional[float] = None
    modelScore: Optional[float] = None
    ruleScore: Optional[float] = None
    deviationFactor: Optional[float] = None
    severity: str = "MEDIUM"
    description: str


class AnomalyResponse(BaseModel):
    id: Optional[str] = None
    deviceId: str
    deviceCode: Optional[str] = None
    hostname: Optional[str] = None
    employeeId: Optional[str] = None
    employeeCode: Optional[str] = None
    employeeName: Optional[str] = None
    departmentName: Optional[str] = None
    windowId: Optional[str] = None
    windowStart: datetime
    windowEnd: datetime
    anomalyScore: float
    classification: str
    severity: str
    detector: str
    modelVersion: Optional[str] = None
    confidenceStatus: str
    status: str = "OPEN"
    eventCount: int = 0
    reasons: List[ReasonItem] = []
    contributingFactors: Dict[str, float] = {}
    detectedAt: Optional[datetime] = None


class AnomalyEventItem(BaseModel):
    id: str
    eventUuid: str
    eventType: str
    category: str
    severity: str
    occurredAt: datetime
    details: Dict[str, Any] = {}


class EntityBehaviorProfile(BaseModel):
    entityType: str
    entityId: str
    entityName: Optional[str] = None
    code: Optional[str] = None
    confidenceStatus: str
    sampleCount: int = 0
    calculatedAt: Optional[datetime] = None
    baselineMetrics: Dict[str, Any] = {}
    recentFeatures: Dict[str, float] = {}
    recentAnomalies: List[AnomalyResponse] = []


class ModelItem(BaseModel):
    id: str
    modelVersion: str
    algorithm: str
    status: str
    featureSchemaVersion: str
    trainingSamples: int
    trainingWindowStart: Optional[datetime] = None
    trainingWindowEnd: Optional[datetime] = None
    metrics: Dict[str, Any] = {}
    artifactPath: Optional[str] = None
    isActive: bool
    createdAt: datetime
    trainedAt: Optional[datetime] = None
