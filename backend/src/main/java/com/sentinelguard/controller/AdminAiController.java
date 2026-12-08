package com.sentinelguard.controller;

import com.sentinelguard.dto.*;
import com.sentinelguard.service.AiAdminService;
import com.sentinelguard.service.IncidentReviewService;
import java.security.Principal;
import io.swagger.v3.oas.annotations.Operation;
import io.swagger.v3.oas.annotations.security.SecurityRequirement;
import io.swagger.v3.oas.annotations.tags.Tag;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Sort;
import org.springframework.format.annotation.DateTimeFormat;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.*;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@RestController
@RequestMapping("/api/v1/admin/ai")
@Tag(name = "Admin - AI Behavioral Analytics", description = "AI threat detection, baseline profiling, and model management")
@SecurityRequirement(name = "BearerAuth")
public class AdminAiController {

    private final AiAdminService aiAdminService;

    private final IncidentReviewService reviews;
    private final com.sentinelguard.service.AiEngineClient engine;

    public AdminAiController(AiAdminService aiAdminService, IncidentReviewService reviews, com.sentinelguard.service.AiEngineClient engine) {
        this.aiAdminService = aiAdminService;
        this.reviews = reviews;
        this.engine = engine;
    }

    @PatchMapping("/anomalies/{id}/review")
    public AnomalyResponse review(@PathVariable UUID id, @RequestBody IncidentReviewService.Transition change, Principal principal) {
        return reviews.review(id, change, principal.getName());
    }

    @GetMapping("/anomalies/{id}/report")
    public IncidentReviewService.Report report(@PathVariable UUID id) {
        return reviews.report(id);
    }

    @GetMapping("/risk")
    public List<IncidentReviewService.RiskSummary> riskQueue() {
        return reviews.riskQueue();
    }

    @GetMapping("/policy")
    public Map<String,Object> policy() { return engine.policy(); }

    @GetMapping("/decisions")
    public List<Map<String,Object>> decisions(@RequestParam(required=false) UUID employeeId,
            @RequestParam(defaultValue="0") int page, @RequestParam(defaultValue="20") int size) {
        return reviews.decisions(employeeId, page, size);
    }

    @GetMapping("/status")
    @Operation(summary = "Get AI engine status", description = "Retrieves active model status, training statistics, and device baseline coverage")
    public ResponseEntity<AiStatusResponse> getAiStatus() {
        return ResponseEntity.ok(aiAdminService.getAiStatus());
    }

    @GetMapping("/anomalies")
    @Operation(summary = "Query behavioral anomalies", description = "Paginated list of detected anomalies with multi-criteria filtering")
    public ResponseEntity<Page<AnomalyResponse>> getAnomalies(
            @RequestParam(required = false) UUID deviceId,
            @RequestParam(required = false) UUID employeeId,
            @RequestParam(required = false) String classification,
            @RequestParam(required = false) String status,
            @RequestParam(required = false) String severity,
            @RequestParam(required = false) String detector,
            @RequestParam(required = false) BigDecimal minScore,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime startDate,
            @RequestParam(required = false) @DateTimeFormat(iso = DateTimeFormat.ISO.DATE_TIME) LocalDateTime endDate,
            @RequestParam(defaultValue = "0") int page,
            @RequestParam(defaultValue = "20") int size,
            @RequestParam(defaultValue = "detectedAt") String sortBy,
            @RequestParam(defaultValue = "desc") String direction
    ) {
        if (page < 0 || size < 1 || !java.util.Set.of("detectedAt", "anomalyScore", "severity", "windowStart", "windowEnd", "status").contains(sortBy)
                || (startDate != null && endDate != null && endDate.isBefore(startDate)))
            throw new com.sentinelguard.exception.BadRequestException("Invalid alert query");
        Sort sort = direction.equalsIgnoreCase("asc")
                ? Sort.by(sortBy).ascending()
                : Sort.by(sortBy).descending();
        PageRequest pageRequest = PageRequest.of(page, Math.min(size, 100), sort);

        return ResponseEntity.ok(aiAdminService.getAnomalies(
                deviceId, employeeId, classification, status, severity, detector, minScore, startDate, endDate, pageRequest
        ));
    }

    @GetMapping("/anomalies/{id}")
    @Operation(summary = "Get anomaly details", description = "Retrieves full details and explainability evidence for a specific anomaly")
    public ResponseEntity<AnomalyResponse> getAnomalyById(@PathVariable UUID id) {
        return ResponseEntity.ok(aiAdminService.getAnomalyById(id));
    }

    @GetMapping("/anomalies/{id}/events")
    @Operation(summary = "Get supporting endpoint events", description = "Retrieves the underlying endpoint security events that occurred within the anomalous observation window")
    public ResponseEntity<List<EventResponse>> getAnomalyEvents(
            @PathVariable UUID id,
            @RequestParam(defaultValue = "50") int limit
    ) {
        return ResponseEntity.ok(aiAdminService.getAnomalyEvents(id, limit));
    }

    @GetMapping("/devices/{id}/behavior")
    @Operation(summary = "Get device behavioral profile", description = "Retrieves statistical normal baselines, recent feature values, and top anomalies for a device")
    public ResponseEntity<EntityBehaviorProfileResponse> getDeviceBehavior(@PathVariable UUID id) {
        return ResponseEntity.ok(aiAdminService.getDeviceBehavior(id));
    }

    @GetMapping("/employees/{id}/behavior")
    @Operation(summary = "Get employee behavioral profile", description = "Retrieves statistical normal baselines and historical anomalies for an employee")
    public ResponseEntity<EntityBehaviorProfileResponse> getEmployeeBehavior(@PathVariable UUID id) {
        return ResponseEntity.ok(aiAdminService.getEmployeeBehavior(id));
    }

    @GetMapping("/models")
    @Operation(summary = "Get AI model history", description = "Lists all registered AI model versions and their training metadata")
    public ResponseEntity<List<AiModelResponse>> getAiModels() {
        return ResponseEntity.ok(aiAdminService.getAiModels());
    }

    @PostMapping("/models/train")
    @Operation(summary = "Trigger model training", description = "Triggers the AI engine training pipeline to compute baselines and train a versioned Isolation Forest model")
    public ResponseEntity<TrainModelResponse> triggerModelTraining(@RequestBody(required = false) TrainModelRequest request) {
        if (request == null) {
            request = new TrainModelRequest();
        }
        return ResponseEntity.ok(aiAdminService.triggerModelTraining(request));
    }

    @PostMapping("/analyze")
    @Operation(summary = "Trigger batch behavioral analysis", description = "Evaluates recent unanalyzed feature windows against active models and baselines")
    public ResponseEntity<Map<String, Object>> triggerBatchAnalysis(@RequestParam(defaultValue = "200") int limit) {
        return ResponseEntity.ok(aiAdminService.triggerBatchAnalysis(limit));
    }
}
