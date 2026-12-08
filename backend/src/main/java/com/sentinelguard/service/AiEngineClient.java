package com.sentinelguard.service;

import com.sentinelguard.dto.TrainModelRequest;
import com.sentinelguard.dto.TrainModelResponse;
import lombok.extern.slf4j.Slf4j;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.web.client.RestTemplateBuilder;
import org.springframework.http.*;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

import java.time.Duration;
import java.util.Collections;
import java.util.HashMap;
import java.util.Map;

@Slf4j
@Service
public class AiEngineClient {

    private final RestTemplate restTemplate;
    private final String baseUrl;
    private final String internalApiKey;

    public AiEngineClient(
            RestTemplateBuilder restTemplateBuilder,
            @Value("${app.ai-engine.url:http://localhost:8001}") String baseUrl,
            @Value("${app.ai-engine.api-key}") String internalApiKey,
            @Value("${app.ai-engine.connect-timeout-ms:3000}") int connectTimeoutMs,
            @Value("${app.ai-engine.read-timeout-ms:30000}") int readTimeoutMs
    ) {
        this.baseUrl = baseUrl.replaceAll("/+$", "");
        this.internalApiKey = internalApiKey;
        this.restTemplate = restTemplateBuilder
                .setConnectTimeout(Duration.ofMillis(connectTimeoutMs))
                .setReadTimeout(Duration.ofMillis(readTimeoutMs))
                .build();
    }

    public boolean isHealthy() {
        try {
            ResponseEntity<String> response = restTemplate.getForEntity(baseUrl + "/health", String.class);
            return response.getStatusCode() == HttpStatus.OK;
        } catch (Exception e) {
            log.debug("AI Engine health check unreachable: {}", e.getMessage());
            return false;
        }
    }

    public Map<String, Object> policy() {
        return restTemplate.exchange(baseUrl + "/api/v1/ai/policy", HttpMethod.GET,
                new HttpEntity<>(createHeaders()),
                new org.springframework.core.ParameterizedTypeReference<Map<String, Object>>() {}).getBody();
    }

    public TrainModelResponse triggerTraining(TrainModelRequest request) {
        HttpHeaders headers = createHeaders();
        HttpEntity<TrainModelRequest> entity = new HttpEntity<>(request, headers);

        try {
            ResponseEntity<TrainModelResponse> response = restTemplate.postForEntity(
                    baseUrl + "/api/v1/ai/train", entity, TrainModelResponse.class
            );
            return response.getBody();
        } catch (Exception e) {
            log.error("Failed to trigger AI engine model training: {}", e.getMessage());
            return TrainModelResponse.builder()
                    .status("FAILED")
                    .message("AI engine communication failure: " + e.getMessage())
                    .metrics(Collections.emptyMap())
                    .build();
        }
    }

    public Map<String, Object> triggerBatchAnalysis(int limit) {
        HttpHeaders headers = createHeaders();
        HttpEntity<Void> entity = new HttpEntity<>(headers);

        try {
            ResponseEntity<Map<String, Object>> response = restTemplate.exchange(
                    baseUrl + "/api/v1/ai/analyze?limit=" + limit,
                    HttpMethod.POST,
                    entity,
                    new org.springframework.core.ParameterizedTypeReference<Map<String, Object>>() {}
            );
            return response.getBody() != null ? response.getBody() : Collections.emptyMap();
        } catch (Exception e) {
            log.error("Failed to trigger batch AI inference: {}", e.getMessage());
            Map<String, Object> fallback = new HashMap<>();
            fallback.put("status", "FAILED");
            fallback.put("error", e.getMessage());
            return fallback;
        }
    }

    private HttpHeaders createHeaders() {
        HttpHeaders headers = new HttpHeaders();
        headers.setContentType(MediaType.APPLICATION_JSON);
        headers.set("X-Internal-Service-Key", internalApiKey);
        return headers;
    }
}
