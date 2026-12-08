package com.sentinelguard.service;

import lombok.RequiredArgsConstructor;
import lombok.extern.slf4j.Slf4j;
import org.springframework.boot.autoconfigure.condition.ConditionalOnProperty;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Service;

@Service
@Slf4j
@RequiredArgsConstructor
@ConditionalOnProperty(name = "app.analysis.enabled", havingValue = "true")
public class ScheduledAnalysis {
    private final AiEngineClient ai;

    @Scheduled(fixedDelayString = "${app.analysis.interval-ms:60000}")
    public void openAlertsForClosedWindows() {
        var result = ai.triggerBatchAnalysis(200);
        if ("FAILED".equals(result.get("status"))) log.warn("Scheduled analysis failed. Will retry next interval.");
    }
}
