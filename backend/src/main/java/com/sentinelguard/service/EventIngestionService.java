package com.sentinelguard.service;

import com.fasterxml.jackson.databind.ObjectMapper;
import com.sentinelguard.dto.AgentEventBatchRequest;
import com.sentinelguard.dto.AgentEventBatchResponse;
import com.sentinelguard.dto.AgentEventItem;
import com.sentinelguard.dto.EventResponse;
import com.sentinelguard.entity.*;
import com.sentinelguard.exception.BadRequestException;
import com.sentinelguard.exception.UnauthorizedAgentException;
import com.sentinelguard.repository.DeviceCredentialRepository;
import com.sentinelguard.repository.DeviceRepository;
import com.sentinelguard.repository.EndpointEventRepository;
import com.sentinelguard.security.CryptoUtil;
import lombok.extern.slf4j.Slf4j;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.util.StringUtils;

import java.time.LocalDateTime;
import java.util.*;

@Slf4j
@Service
public class EventIngestionService {

    private final DeviceCredentialRepository deviceCredentialRepository;
    private final DeviceRepository deviceRepository;
    private final EndpointEventRepository endpointEventRepository;
    private final SseBroadcasterService sseBroadcasterService;
    private final ObjectMapper objectMapper;

    public EventIngestionService(
            DeviceCredentialRepository deviceCredentialRepository,
            DeviceRepository deviceRepository,
            EndpointEventRepository endpointEventRepository,
            SseBroadcasterService sseBroadcasterService,
            ObjectMapper objectMapper) {
        this.deviceCredentialRepository = deviceCredentialRepository;
        this.deviceRepository = deviceRepository;
        this.endpointEventRepository = endpointEventRepository;
        this.sseBroadcasterService = sseBroadcasterService;
        this.objectMapper = objectMapper;
    }

    @Transactional
    public AgentEventBatchResponse ingestBatch(String authorizationHeader, AgentEventBatchRequest batchRequest) {
        if (!StringUtils.hasText(authorizationHeader)) {
            throw new UnauthorizedAgentException("Missing Authorization header");
        }

        String credential = authorizationHeader.startsWith("Bearer ")
                ? authorizationHeader.substring(7).trim()
                : authorizationHeader.trim();

        if (credential.isEmpty()) {
            throw new UnauthorizedAgentException("Missing device credential");
        }

        String credentialHash = CryptoUtil.sha256Hex(credential);

        DeviceCredential deviceCredential = deviceCredentialRepository.lockForUpload(credentialHash)
                .orElseThrow(() -> new UnauthorizedAgentException("Invalid or revoked device credential"));

        Device device = deviceCredential.getDevice();

        if (device.getStatus() != DeviceStatus.ACTIVE) {
            log.warn("Event ingestion rejected for device '{}': status is {}", device.getDeviceCode(), device.getStatus());
            throw new UnauthorizedAgentException("Device is not in ACTIVE state (current status: " + device.getStatus() + ")");
        }

        List<AgentEventItem> events = batchRequest.getEvents();
        if (events == null || events.isEmpty()) {
            throw new BadRequestException("Event batch cannot be empty");
        }

        if (events.size() > 500) {
            throw new BadRequestException("Batch size exceeds maximum limit of 500 events");
        }

        LocalDateTime now = LocalDateTime.now();
        LocalDateTime utcNow = LocalDateTime.now(java.time.ZoneOffset.UTC);
        int processedCount = 0;
        int duplicateCount = 0;
        List<EventResponse> newlySavedResponses = new ArrayList<>();
        Set<UUID> batchSeenUuids = new HashSet<>();

        for (AgentEventItem item : events) {
            if (item == null || item.getEventId() == null) {
                throw new BadRequestException("Each event requires a valid ID");
            }
            if (item.getDeviceId() != null && !device.getId().equals(item.getDeviceId())) {
                throw new UnauthorizedAgentException("Event identity does not match credential");
            }

            // Deduplication check by event UUID within batch and in DB
            var previous = endpointEventRepository.findByEventUuid(item.getEventId());
            if (previous.isPresent() && !previous.get().getDevice().getId().equals(device.getId())) {
                throw new com.sentinelguard.exception.ConflictException("Event identifier conflict");
            }
            if (batchSeenUuids.contains(item.getEventId()) || previous.isPresent()) {
                log.debug("Duplicate event ignored: {}", item.getEventId());
                duplicateCount++;
                continue;
            }
            batchSeenUuids.add(item.getEventId());

            // Validate timestamps: prevent events more than 1 hour into the future
            LocalDateTime occurredAt = item.getOccurredAt();
            if (occurredAt == null) {
                occurredAt = utcNow;
            } else if (occurredAt.isAfter(utcNow.plusHours(1))) {
                log.warn("Event {} occurredAt is in the future ({} vs server {}). Adjusting to server time.",
                        item.getEventId(), occurredAt, now);
                occurredAt = utcNow;
            }

            // Convert and sanitize details
            String detailsJson = "{}";
            Map<String, Object> detailsMap = telemetryDetails(item);
            try {
                detailsJson = objectMapper.writeValueAsString(detailsMap);
            } catch (Exception e) {
                throw new BadRequestException("Invalid telemetry metadata");
            }

            EventSeverity severity = item.getSeverity() != null ? item.getSeverity() : EventSeverity.INFO;
            String source = "WINDOWS_AGENT";

            EndpointEvent entity = EndpointEvent.builder()
                    .eventUuid(item.getEventId())
                    .device(device)
                    .eventType(item.getEventType())
                    .category(item.getCategory())
                    .severity(severity)
                    .occurredAt(occurredAt)
                    .receivedAt(utcNow)
                    .source(source)
                    .detailsJson(detailsJson)
                    .build();

            EndpointEvent saved = endpointEventRepository.save(entity);
            processedCount++;

            // Prepare DTO for live streaming
            EventResponse responseDto = EventResponse.builder()
                    .id(saved.getId())
                    .eventUuid(saved.getEventUuid())
                    .deviceId(device.getId())
                    .deviceCode(device.getDeviceCode())
                    .hostname(device.getHostname())
                    .employeeId(device.getEmployee() != null ? device.getEmployee().getId() : null)
                    .employeeCode(device.getEmployee() != null ? device.getEmployee().getEmployeeCode() : null)
                    .employeeName(device.getEmployee() != null ? device.getEmployee().getFullName() : null)
                    .departmentName(device.getEmployee() != null && device.getEmployee().getDepartment() != null
                            ? device.getEmployee().getDepartment().getName() : null)
                    .eventType(saved.getEventType())
                    .category(saved.getCategory())
                    .severity(saved.getSeverity())
                    .occurredAt(saved.getOccurredAt())
                    .receivedAt(saved.getReceivedAt())
                    .source(saved.getSource())
                    .details(detailsMap)
                    .build();

            newlySavedResponses.add(responseDto);
        }

        // Update device state and agent health telemetry
        device.setLastSeenAt(now);
        device.setLastEventUploadAt(now);
        if (StringUtils.hasText(batchRequest.getMonitoringStatus())) {
            device.setMonitoringStatus(batchRequest.getMonitoringStatus());
        }
        if (StringUtils.hasText(batchRequest.getProcessMonitorStatus())) {
            device.setProcessMonitorStatus(batchRequest.getProcessMonitorStatus());
        }
        if (StringUtils.hasText(batchRequest.getUsbMonitorStatus())) {
            device.setUsbMonitorStatus(batchRequest.getUsbMonitorStatus());
        }
        if (StringUtils.hasText(batchRequest.getClipboardMonitorStatus())) {
            device.setClipboardMonitorStatus(batchRequest.getClipboardMonitorStatus());
        }
        if (StringUtils.hasText(batchRequest.getScreenMonitorStatus())) {
            device.setScreenMonitorStatus(batchRequest.getScreenMonitorStatus());
        }
        if (batchRequest.getQueuePendingCount() != null) {
            device.setQueuePendingCount(batchRequest.getQueuePendingCount());
        }
        if (StringUtils.hasText(batchRequest.getMonitoringErrors())) {
            device.setMonitoringErrors(batchRequest.getMonitoringErrors());
        }
        deviceRepository.save(device);

        deviceCredential.setLastUsedAt(now);
        deviceCredentialRepository.save(deviceCredential);

        log.info("Batch processed from device '{}': {} new events, {} duplicates",
                device.getDeviceCode(), processedCount, duplicateCount);

        // Broadcast newly ingested events to active SSE streams asynchronously
        org.springframework.transaction.support.TransactionSynchronizationManager.registerSynchronization(
            new org.springframework.transaction.support.TransactionSynchronization() {
                @Override public void afterCommit() {
                    newlySavedResponses.forEach(sseBroadcasterService::broadcastEvent);
                }
            }
        );

        return AgentEventBatchResponse.builder()
                .status("ACCEPTED")
                .processedCount(processedCount)
                .duplicateCount(duplicateCount)
                .serverTime(now)
                .build();
    }
    private Map<String, Object> telemetryDetails(AgentEventItem item) {
        var category = item.getCategory();
        boolean matches = switch (item.getEventType()) {
            case CLIPBOARD_CHANGED -> category == EventCategory.CLIPBOARD;
            case PROCESS_STARTED, PROCESS_STOPPED -> category == EventCategory.PROCESS;
            case USB_CONNECTED, USB_DISCONNECTED -> category == EventCategory.USB;
            case APPLICATION_DETECTED, APPLICATION_EXITED -> category == EventCategory.SCREEN_RECORDING
                    || category == EventCategory.SCREEN_SHARING;
        };
        if (!matches) throw new BadRequestException("Event category does not match event type");
        return TelemetryMetadata.project(category, item.getDetails());
    }
}
