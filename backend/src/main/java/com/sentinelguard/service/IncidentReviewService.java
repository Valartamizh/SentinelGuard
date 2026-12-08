package com.sentinelguard.service;

import com.sentinelguard.dto.AnomalyResponse;
import com.sentinelguard.exception.BadRequestException;
import com.sentinelguard.exception.ConflictException;
import com.sentinelguard.exception.ResourceNotFoundException;
import lombok.RequiredArgsConstructor;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Isolation;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;

@Service
@RequiredArgsConstructor
public class IncidentReviewService {
    private final JdbcTemplate jdbc;
    private final AiAdminService analytics;

    public record Transition(String expectedStatus, String status, String note) {}
    public record Report(AnomalyResponse alert, List<UUID> evidenceEventIds, List<Map<String, Object>> events,
                         List<Map<String, Object>> history, Map<String,Object> decision) {}
    private final com.fasterxml.jackson.databind.ObjectMapper mapper;

    private Map<String,Object> snapshot(String json) {
        try { return mapper.readValue(json, new com.fasterxml.jackson.core.type.TypeReference<Map<String,Object>>() {}); }
        catch (java.io.IOException e) { throw new IllegalStateException("Invalid stored decision", e); }
    }

    public List<Map<String,Object>> decisions(UUID employee, int page, int size) {
        if (page < 0 || size < 1 || size > 100) throw new BadRequestException("Invalid decision pagination");
        return jdbc.query("""
                SELECT jsonb_build_object('id', s.id, 'windowStart', w.window_start, 'windowEnd', w.window_end,
                    'employeeId', w.employee_id, 'employeeCode', e.employee_code, 'deviceCode', d.device_code,
                    'score', s.score, 'severity', s.severity, 'policyId', s.policy_id, 'modelVersion', s.model_version,
                    'scoredAt', s.scored_at, 'peer', s.peer)::text
                FROM window_decisions s JOIN behavioral_feature_windows w ON w.id=s.window_id
                JOIN devices d ON d.id=w.device_id LEFT JOIN employees e ON e.id=w.employee_id
                WHERE (CAST(? AS uuid) IS NULL OR w.employee_id=?)
                ORDER BY s.scored_at DESC,s.id DESC LIMIT ? OFFSET ?
                """, (rs, i) -> snapshot(rs.getString(1)), employee, employee, size, (long) page * size);
    }

    public record RiskSummary(UUID employeeId, String employeeCode, String employeeName, UUID alertId,
                              java.math.BigDecimal score, long windows, String confidenceStatus) {}

    public List<RiskSummary> riskQueue() {
        // Prioritize the strongest evidence-backed, non-dismissed window per employee in the last week.
        // Collapse multiple detector records for the same window before counting observations.
        return jdbc.query("""
                WITH observations AS (
                    SELECT a.*, row_number() OVER (
                        PARTITION BY a.employee_id, a.device_id, a.window_start, a.window_end
                        ORDER BY a.anomaly_score DESC, a.id) AS duplicate_rank
                    FROM behavioral_anomalies a
                    WHERE a.status <> 'DISMISSED' AND a.classification IN ('SUSPICIOUS','ANOMALOUS')
                      AND a.window_end BETWEEN ? AND ?
                      AND EXISTS (SELECT 1 FROM anomaly_events ev WHERE ev.anomaly_id = a.id)
                ), ranked AS (
                    SELECT o.*, count(*) OVER (PARTITION BY employee_id) AS windows,
                           row_number() OVER (PARTITION BY employee_id ORDER BY anomaly_score DESC, window_end DESC, id) AS priority
                    FROM observations o WHERE duplicate_rank = 1
                )
                SELECT e.id, e.employee_code, e.full_name, a.id AS alert_id, a.anomaly_score, a.windows, a.confidence_status
                FROM ranked a JOIN employees e ON e.id = a.employee_id WHERE priority = 1
                ORDER BY a.anomaly_score DESC, a.windows DESC, e.id
                """, (rs, i) -> new RiskSummary(rs.getObject("id", UUID.class), rs.getString("employee_code"),
                        rs.getString("full_name"), rs.getObject("alert_id", UUID.class), rs.getBigDecimal("anomaly_score"),
                        rs.getLong("windows"), rs.getString("confidence_status")),
                java.time.LocalDateTime.now(java.time.ZoneOffset.UTC).minusDays(7), java.time.LocalDateTime.now(java.time.ZoneOffset.UTC));
    }

    @Transactional
    public AnomalyResponse review(UUID id, Transition request, String reviewer) {
        if (request.status() == null || !Set.of("INVESTIGATING", "DISMISSED", "CONFIRMED").contains(request.status())) {
            throw new BadRequestException("Select a supported review status");
        }
        String note = request.note() == null ? "" : request.note().strip();
        if (note.length() > 1000) throw new BadRequestException("Review notes are limited to 1000 characters");
        var existing = jdbc.queryForList("SELECT status FROM behavioral_anomalies WHERE id = ? FOR UPDATE", String.class, id);
        if (existing.isEmpty()) throw new ResourceNotFoundException("Alert does not exist");
        String previous = existing.get(0);
        if (!previous.equals(request.expectedStatus())) throw new ConflictException("Alert changed. Reload before reviewing.");
        boolean valid = previous.equals("OPEN") && request.status().equals("INVESTIGATING")
                || previous.equals("INVESTIGATING") && Set.of("CONFIRMED", "DISMISSED").contains(request.status());
        if (!valid) throw new BadRequestException("Invalid review transition");
        jdbc.update("UPDATE behavioral_anomalies SET status = ? WHERE id = ?", request.status(), id);
        jdbc.update("INSERT INTO incident_reviews(anomaly_id, previous_status, status, reviewer, note) VALUES (?, ?, ?, ?, ?)",
                id, previous, request.status(), reviewer, note);
        return analytics.getAnomalyById(id);
    }

    @Transactional(readOnly = true, isolation = Isolation.REPEATABLE_READ)
    public Report report(UUID id) {
        var alert = analytics.getAnomalyById(id);
        var evidence = jdbc.queryForList("SELECT event_id FROM anomaly_events WHERE anomaly_id = ? ORDER BY event_id", UUID.class, id);
        var history = jdbc.queryForList("SELECT previous_status, status, reviewer, reviewed_at, note FROM incident_reviews WHERE anomaly_id = ? ORDER BY id", id);
        var events = jdbc.queryForList("""
                SELECT e.id, e.occurred_at, e.event_type, e.category, e.severity, e.source
                FROM anomaly_events l JOIN endpoint_events e ON e.id=l.event_id
                WHERE l.anomaly_id=? ORDER BY e.occurred_at,e.id
                """, id);
        var decisions = jdbc.query("""
                SELECT jsonb_build_object('policyId',policy_id,'policy',policy,'peer',peer,'scoredAt',scored_at)::text
                FROM window_decisions WHERE window_id=? AND model_version=? AND event_count=? AND score=?
                  AND scored_at <= COALESCE((SELECT min(reviewed_at) FROM incident_reviews WHERE anomaly_id=?), now())
                ORDER BY scored_at DESC,id DESC LIMIT 1
                """, (rs,i) -> snapshot(rs.getString(1)), alert.getWindowId(), alert.getModelVersion(),
                alert.getEventCount(), alert.getAnomalyScore(), id);
        return new Report(alert, evidence, events, history, decisions.isEmpty() ? Map.of() : decisions.get(0));
    }
}
