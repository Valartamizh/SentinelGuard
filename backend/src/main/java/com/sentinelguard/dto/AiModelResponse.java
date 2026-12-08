package com.sentinelguard.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;
import java.util.Map;
import java.util.UUID;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AiModelResponse {
    private UUID id;
    private String modelVersion;
    private String algorithm;
    private String status;
    private String featureSchemaVersion;
    private Integer trainingSamples;
    private LocalDateTime trainingWindowStart;
    private LocalDateTime trainingWindowEnd;
    private Map<String, Object> metrics;
    private String artifactPath;
    private Boolean isActive;
    private LocalDateTime createdAt;
    private LocalDateTime trainedAt;
}
