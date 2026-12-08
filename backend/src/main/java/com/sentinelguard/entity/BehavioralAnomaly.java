package com.sentinelguard.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UuidGenerator;
import org.hibernate.type.SqlTypes;

import java.math.BigDecimal;
import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "behavioral_anomalies")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
@ToString(exclude = {"device", "employee", "window"})
public class BehavioralAnomaly {

    @Id
    @UuidGenerator
    @Column(updatable = false, nullable = false)
    private UUID id;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "device_id", nullable = false)
    private Device device;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "employee_id")
    private Employee employee;

    @ManyToOne(fetch = FetchType.LAZY)
    @JoinColumn(name = "window_id")
    private BehavioralFeatureWindow window;

    @Column(name = "window_start", nullable = false)
    private LocalDateTime windowStart;

    @Column(name = "window_end", nullable = false)
    private LocalDateTime windowEnd;

    @Column(name = "anomaly_score", nullable = false, precision = 5, scale = 2)
    private BigDecimal anomalyScore;

    @Builder.Default
    @Column(name = "classification", nullable = false, length = 32)
    private String classification = "NORMAL";

    @Builder.Default
    @Column(name = "severity", nullable = false, length = 20)
    private String severity = "INFO";

    @Builder.Default
    @Column(name = "detector", nullable = false, length = 64)
    private String detector = "ISOLATION_FOREST";

    @Column(name = "model_version", length = 64)
    private String modelVersion;

    @Builder.Default
    @Column(name = "confidence_status", nullable = false, length = 32)
    private String confidenceStatus = "SUFFICIENT_DATA";

    @Builder.Default
    @Column(name = "status", nullable = false, length = 32)
    private String status = "OPEN";

    @Builder.Default
    @Column(name = "event_count", nullable = false)
    private Integer eventCount = 0;

    @Builder.Default
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "reasons_json", nullable = false, columnDefinition = "jsonb")
    private String reasonsJson = "[]";

    @Builder.Default
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "contributing_factors", nullable = false, columnDefinition = "jsonb")
    private String contributingFactors = "{}";

    @Column(name = "detected_at", nullable = false, updatable = false)
    private LocalDateTime detectedAt;

    @PrePersist
    protected void onCreate() {
        if (detectedAt == null) {
            detectedAt = LocalDateTime.now();
        }
        if (classification == null) {
            classification = "NORMAL";
        }
        if (severity == null) {
            severity = "INFO";
        }
        if (detector == null) {
            detector = "ISOLATION_FOREST";
        }
        if (confidenceStatus == null) {
            confidenceStatus = "SUFFICIENT_DATA";
        }
        if (status == null) {
            status = "OPEN";
        }
        if (eventCount == null) {
            eventCount = 0;
        }
        if (reasonsJson == null) {
            reasonsJson = "[]";
        }
        if (contributingFactors == null) {
            contributingFactors = "{}";
        }
    }
}
