package com.sentinelguard.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.util.Map;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class TrainModelResponse {
    private String status;
    private String modelVersion;
    private Integer trainingSamples;
    private String message;
    private Map<String, Object> metrics;
    private String artifactPath;
}
