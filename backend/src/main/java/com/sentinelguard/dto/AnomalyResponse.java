package com.sentinelguard.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AnomalyResponse {
    private UUID id;
    private UUID deviceId;
    private String deviceCode;
    private String hostname;
    private UUID employeeId;
    private String employeeCode;
    private String employeeName;
    private String departmentName;
    private UUID windowId;
    private LocalDateTime windowStart;
    private LocalDateTime windowEnd;
    private BigDecimal anomalyScore;
    private String classification;
    private String severity;
    private String detector;
    private String modelVersion;
    private String confidenceStatus;
    private String status;
    private Integer eventCount;
    private List<Map<String, Object>> reasons;
    private Map<String, Object> contributingFactors;
    private LocalDateTime detectedAt;
}
