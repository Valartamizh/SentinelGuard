package com.sentinelguard.service;

import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sentinelguard.dto.*;
import com.sentinelguard.entity.*;
import com.sentinelguard.exception.ResourceNotFoundException;
import com.sentinelguard.repository.*;
import jakarta.persistence.criteria.Predicate;
import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.data.domain.Page;
import org.springframework.data.domain.PageRequest;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.domain.Specification;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.*;
import java.util.stream.Collectors;

@Slf4j
@Service
@RequiredArgsConstructor
public class AiAdminService {

    private final AiModelRepository aiModelRepository;
    private final BehavioralFeatureWindowRepository behavioralFeatureWindowRepository;
    private final BehavioralBaselineRepository behavioralBaselineRepository;
    private final BehavioralAnomalyRepository behavioralAnomalyRepository;
    private final AnomalyEventRepository anomalyEventRepository;
    private final DeviceRepository deviceRepository;
    private final EmployeeRepository employeeRepository;
    private final AiEngineClient aiEngineClient;
    private final EventAdminService eventAdminService;
    private final ObjectMapper objectMapper;
    private final org.springframework.jdbc.core.JdbcTemplate jdbc;

    @Transactional(readOnly = true)
    public AiStatusResponse getAiStatus() {
        Optional<AiModel> activeModelOpt = aiModelRepository.findFirstActiveModel("ISOLATION_FOREST");
        boolean isConnected = aiEngineClient.isHealthy();

        long totalWindows = jdbc.queryForObject("SELECT count(*) FROM analysis_checkpoints", Long.class);
        long totalAnomalies = behavioralAnomalyRepository.count();
        long activeBaselines = deviceRepository.countWithActiveBaseline();
        long awaitingBaselines = deviceRepository.countByStatus(DeviceStatus.ACTIVE) - activeBaselines;

        AiModel activeModel = activeModelOpt.orElse(null);

        return AiStatusResponse.builder()
                .status(activeModel != null && "READY".equals(activeModel.getStatus()) ? "READY" : "NOT_TRAINED")
                .activeModelVersion(activeModel != null ? activeModel.getModelVersion() : null)
                .algorithm(activeModel != null ? activeModel.getAlgorithm() : "ISOLATION_FOREST")
                .featureSchemaVersion(activeModel != null ? activeModel.getFeatureSchemaVersion() : "v1.0")
                .trainingSamples(activeModel != null ? activeModel.getTrainingSamples() : 0)
                .trainedAt(activeModel != null ? activeModel.getTrainedAt() : null)
                .totalAnalyzedWindows(totalWindows)
                .totalAnomalies(totalAnomalies)
                .devicesSufficientHistory(activeBaselines)
                .devicesAwaitingBaseline(awaitingBaselines)
                .aiEngineConnected(isConnected)
                .build();
    }

    @Transactional(readOnly = true)
    public Page<AnomalyResponse> getAnomalies(
            UUID deviceId,
            UUID employeeId,
            String classification,
            String reviewStatus,
            String severity,
            String detector,
            BigDecimal minScore,
            LocalDateTime startDate,
            LocalDateTime endDate,
            Pageable pageable
    ) {
        Specification<BehavioralAnomaly> spec = (root, query, cb) -> {
            List<Predicate> predicates = new ArrayList<>();
            if (StringUtils.hasText(reviewStatus)) predicates.add(cb.equal(root.get("status"), reviewStatus));

            if (deviceId != null) {
                predicates.add(cb.equal(root.get("device").get("id"), deviceId));
            }
            if (employeeId != null) {
                predicates.add(cb.equal(root.get("employee").get("id"), employeeId));
            }
            if (StringUtils.hasText(classification)) {
                predicates.add(cb.equal(cb.upper(root.get("classification")), classification.toUpperCase()));
            }
            if (StringUtils.hasText(severity)) {
                predicates.add(cb.equal(cb.upper(root.get("severity")), severity.toUpperCase()));
            }
            if (StringUtils.hasText(detector)) {
                predicates.add(cb.equal(cb.upper(root.get("detector")), detector.toUpperCase()));
            }
            if (minScore != null) {
                predicates.add(cb.greaterThanOrEqualTo(root.get("anomalyScore"), minScore));
            }
            if (startDate != null) {
                predicates.add(cb.greaterThanOrEqualTo(root.get("windowStart"), startDate));
            }
            if (endDate != null) {
                predicates.add(cb.lessThanOrEqualTo(root.get("windowEnd"), endDate));
            }

            return cb.and(predicates.toArray(new Predicate[0]));
        };

        Page<BehavioralAnomaly> page = behavioralAnomalyRepository.findAll(spec, pageable);
        return page.map(this::mapToAnomalyResponse);
    }

    @Transactional(readOnly = true)
    public AnomalyResponse getAnomalyById(UUID id) {
        BehavioralAnomaly anomaly = behavioralAnomalyRepository.findByIdWithDetails(id)
                .orElseThrow(() -> new ResourceNotFoundException("Behavioral anomaly not found with ID: " + id));
        return mapToAnomalyResponse(anomaly);
    }

    @Transactional(readOnly = true)
    public List<EventResponse> getAnomalyEvents(UUID anomalyId, int limit) {
        Pageable pageable = PageRequest.of(0, Math.min(limit, 200));
        List<EndpointEvent> events = anomalyEventRepository.findEventsByAnomalyId(anomalyId, pageable);
        return events.stream()
                .map(eventAdminService::mapToEventResponse)
                .collect(Collectors.toList());
    }

    @Transactional(readOnly = true)
    public EntityBehaviorProfileResponse getDeviceBehavior(UUID deviceId) {
        Device device = deviceRepository.findById(deviceId)
                .orElseThrow(() -> new ResourceNotFoundException("Device not found with ID: " + deviceId));

        Optional<BehavioralBaseline> baselineOpt = behavioralBaselineRepository.findByEntity("DEVICE", deviceId, 15);
        if (baselineOpt.isEmpty() && device.getEmployee() != null) {
            baselineOpt = behavioralBaselineRepository.findByEntity("EMPLOYEE", device.getEmployee().getId(), 15);
        }
        if (baselineOpt.isEmpty()) {
            baselineOpt = behavioralBaselineRepository.findGlobalBaseline(15);
        }

        List<BehavioralFeatureWindow> recentWindows = behavioralFeatureWindowRepository
                .findRecentByDeviceId(deviceId, PageRequest.of(0, 1));
        Map<String, Object> recentFeatures = Collections.emptyMap();
        if (!recentWindows.isEmpty() && StringUtils.hasText(recentWindows.get(0).getFeaturesJson())) {
            recentFeatures = parseJsonMap(recentWindows.get(0).getFeaturesJson());
        }

        List<BehavioralAnomaly> topAnomalies = behavioralAnomalyRepository
                .findTopAnomaliesByDeviceId(deviceId, PageRequest.of(0, 5));

        Map<String, Object> baselineMetrics = Collections.emptyMap();
        if (baselineOpt.isPresent() && StringUtils.hasText(baselineOpt.get().getMetricsJson())) {
            baselineMetrics = parseJsonMap(baselineOpt.get().getMetricsJson());
        }

        return EntityBehaviorProfileResponse.builder()
                .entityType("DEVICE")
                .entityId(device.getId())
                .entityName(device.getHostname())
                .code(device.getDeviceCode())
                .confidenceStatus(baselineOpt.map(BehavioralBaseline::getStatus).orElse("INSUFFICIENT_DATA"))
                .sampleCount(baselineOpt.map(BehavioralBaseline::getSampleCount).orElse(0))
                .calculatedAt(baselineOpt.map(BehavioralBaseline::getCalculatedAt).orElse(null))
                .baselineMetrics(baselineMetrics)
                .recentFeatures(recentFeatures)
                .recentAnomalies(topAnomalies.stream().map(this::mapToAnomalyResponse).collect(Collectors.toList()))
                .build();
    }

    @Transactional(readOnly = true)
    public EntityBehaviorProfileResponse getEmployeeBehavior(UUID employeeId) {
        Employee employee = employeeRepository.findById(employeeId)
                .orElseThrow(() -> new ResourceNotFoundException("Employee not found with ID: " + employeeId));

        Optional<BehavioralBaseline> baselineOpt = behavioralBaselineRepository.findByEntity("EMPLOYEE", employeeId, 15);
        if (baselineOpt.isEmpty()) {
            baselineOpt = behavioralBaselineRepository.findGlobalBaseline(15);
        }

        List<BehavioralAnomaly> topAnomalies = behavioralAnomalyRepository
                .findTopAnomaliesByEmployeeId(employeeId, PageRequest.of(0, 5));

        Map<String, Object> baselineMetrics = Collections.emptyMap();
        if (baselineOpt.isPresent() && StringUtils.hasText(baselineOpt.get().getMetricsJson())) {
            baselineMetrics = parseJsonMap(baselineOpt.get().getMetricsJson());
        }

        return EntityBehaviorProfileResponse.builder()
                .entityType("EMPLOYEE")
                .entityId(employee.getId())
                .entityName(employee.getFullName())
                .code(employee.getEmployeeCode())
                .confidenceStatus(baselineOpt.map(BehavioralBaseline::getStatus).orElse("INSUFFICIENT_DATA"))
                .sampleCount(baselineOpt.map(BehavioralBaseline::getSampleCount).orElse(0))
                .calculatedAt(baselineOpt.map(BehavioralBaseline::getCalculatedAt).orElse(null))
                .baselineMetrics(baselineMetrics)
                .recentFeatures(Collections.emptyMap())
                .recentAnomalies(topAnomalies.stream().map(this::mapToAnomalyResponse).collect(Collectors.toList()))
                .build();
    }

    @Transactional(readOnly = true)
    public List<AiModelResponse> getAiModels() {
        return aiModelRepository.findAllByOrderByCreatedAtDesc().stream()
                .map(this::mapToAiModelResponse)
                .collect(Collectors.toList());
    }

    public TrainModelResponse triggerModelTraining(TrainModelRequest request) {
        log.info("Administrative trigger received: retraining AI model...");
        return aiEngineClient.triggerTraining(request);
    }

    public Map<String, Object> triggerBatchAnalysis(int limit) {
        log.info("Administrative trigger received: batch behavioral inference analysis (limit={})...", limit);
        return aiEngineClient.triggerBatchAnalysis(limit);
    }

    private AnomalyResponse mapToAnomalyResponse(BehavioralAnomaly a) {
        List<Map<String, Object>> reasons = Collections.emptyList();
        if (StringUtils.hasText(a.getReasonsJson())) {
            try {
                reasons = objectMapper.readValue(a.getReasonsJson(), new TypeReference<List<Map<String, Object>>>() {});
            } catch (Exception ex) {
                log.debug("Error parsing reasonsJson for anomaly {}: {}", a.getId(), ex.getMessage());
            }
        }

        Map<String, Object> factors = Collections.emptyMap();
        if (StringUtils.hasText(a.getContributingFactors())) {
            factors = parseJsonMap(a.getContributingFactors());
        }

        return AnomalyResponse.builder()
                .id(a.getId())
                .deviceId(a.getDevice() != null ? a.getDevice().getId() : null)
                .deviceCode(a.getDevice() != null ? a.getDevice().getDeviceCode() : null)
                .hostname(a.getDevice() != null ? a.getDevice().getHostname() : null)
                .employeeId(a.getEmployee() != null ? a.getEmployee().getId() : null)
                .employeeCode(a.getEmployee() != null ? a.getEmployee().getEmployeeCode() : null)
                .employeeName(a.getEmployee() != null ? a.getEmployee().getFullName() : null)
                .departmentName(a.getEmployee() != null && a.getEmployee().getDepartment() != null
                        ? a.getEmployee().getDepartment().getName() : null)
                .windowId(a.getWindow() != null ? a.getWindow().getId() : null)
                .windowStart(a.getWindowStart())
                .windowEnd(a.getWindowEnd())
                .anomalyScore(a.getAnomalyScore())
                .classification(a.getClassification())
                .severity(a.getSeverity())
                .detector(a.getDetector())
                .modelVersion(a.getModelVersion())
                .confidenceStatus(a.getConfidenceStatus())
                .status(a.getStatus())
                .eventCount(a.getEventCount())
                .reasons(reasons)
                .contributingFactors(factors)
                .detectedAt(a.getDetectedAt())
                .build();
    }

    private AiModelResponse mapToAiModelResponse(AiModel m) {
        Map<String, Object> metrics = Collections.emptyMap();
        if (StringUtils.hasText(m.getMetricsJson())) {
            metrics = parseJsonMap(m.getMetricsJson());
        }

        return AiModelResponse.builder()
                .id(m.getId())
                .modelVersion(m.getModelVersion())
                .algorithm(m.getAlgorithm())
                .status(m.getStatus())
                .featureSchemaVersion(m.getFeatureSchemaVersion())
                .trainingSamples(m.getTrainingSamples())
                .trainingWindowStart(m.getTrainingWindowStart())
                .trainingWindowEnd(m.getTrainingWindowEnd())
                .metrics(metrics)
                .artifactPath(m.getArtifactPath())
                .isActive(m.getIsActive())
                .createdAt(m.getCreatedAt())
                .trainedAt(m.getTrainedAt())
                .build();
    }

    private Map<String, Object> parseJsonMap(String json) {
        if (!StringUtils.hasText(json)) return Collections.emptyMap();
        try {
            return objectMapper.readValue(json, new TypeReference<Map<String, Object>>() {});
        } catch (Exception ex) {
            log.debug("Error parsing JSON map: {}", ex.getMessage());
            return Collections.emptyMap();
        }
    }
}
