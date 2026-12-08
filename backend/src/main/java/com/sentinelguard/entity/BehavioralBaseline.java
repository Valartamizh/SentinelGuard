package com.sentinelguard.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UuidGenerator;
import org.hibernate.type.SqlTypes;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "behavioral_baselines")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class BehavioralBaseline {

    @Id
    @UuidGenerator
    @Column(updatable = false, nullable = false)
    private UUID id;

    @Column(name = "entity_type", nullable = false, length = 32)
    private String entityType;

    @Column(name = "entity_id")
    private UUID entityId;

    @Builder.Default
    @Column(name = "baseline_version", nullable = false, length = 64)
    private String baselineVersion = "v1.0";

    @Builder.Default
    @Column(name = "window_size_minutes", nullable = false)
    private Integer windowSizeMinutes = 15;

    @Builder.Default
    @Column(name = "sample_count", nullable = false)
    private Integer sampleCount = 0;

    @Builder.Default
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metrics_json", nullable = false, columnDefinition = "jsonb")
    private String metricsJson = "{}";

    @Builder.Default
    @Column(name = "status", nullable = false, length = 32)
    private String status = "INSUFFICIENT_DATA";

    @Column(name = "calculated_at", nullable = false)
    private LocalDateTime calculatedAt;

    @Column(name = "updated_at", nullable = false)
    private LocalDateTime updatedAt;

    @PrePersist
    protected void onCreate() {
        LocalDateTime now = LocalDateTime.now();
        if (calculatedAt == null) {
            calculatedAt = now;
        }
        if (updatedAt == null) {
            updatedAt = now;
        }
        if (baselineVersion == null) {
            baselineVersion = "v1.0";
        }
        if (status == null) {
            status = "INSUFFICIENT_DATA";
        }
        if (metricsJson == null) {
            metricsJson = "{}";
        }
    }

    @PreUpdate
    protected void onUpdate() {
        updatedAt = LocalDateTime.now();
    }
}
