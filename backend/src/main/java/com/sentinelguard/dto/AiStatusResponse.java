package com.sentinelguard.dto;

import lombok.AllArgsConstructor;
import lombok.Builder;
import lombok.Data;
import lombok.NoArgsConstructor;

import java.time.LocalDateTime;

@Data
@Builder
@NoArgsConstructor
@AllArgsConstructor
public class AiStatusResponse {
    private String status;
    private String activeModelVersion;
    private String algorithm;
    private String featureSchemaVersion;
    private Integer trainingSamples;
    private LocalDateTime trainedAt;
    private Long totalAnalyzedWindows;
    private Long totalAnomalies;
    private Long devicesSufficientHistory;
    private Long devicesAwaitingBaseline;
    private Boolean aiEngineConnected;
}
