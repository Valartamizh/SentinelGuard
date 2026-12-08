package com.sentinelguard.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Map;
import java.util.UUID;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class EntityBehaviorProfileResponse {
    private String entityType;
    private UUID entityId;
    private String entityName;
    private String code;
    private String confidenceStatus;
    private Integer sampleCount;
    private LocalDateTime calculatedAt;
    private Map<String, Object> baselineMetrics;
    private Map<String, Object> recentFeatures;
    private List<AnomalyResponse> recentAnomalies;
}
