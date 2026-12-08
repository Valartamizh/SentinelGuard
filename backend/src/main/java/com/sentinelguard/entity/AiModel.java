package com.sentinelguard.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UuidGenerator;
import org.hibernate.type.SqlTypes;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "ai_models")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
public class AiModel {

    @Id
    @UuidGenerator
    @Column(updatable = false, nullable = false)
    private UUID id;

    @Column(name = "model_version", nullable = false, unique = true, length = 64)
    private String modelVersion;

    @Builder.Default
    @Column(name = "algorithm", nullable = false, length = 64)
    private String algorithm = "ISOLATION_FOREST";

    @Builder.Default
    @Column(name = "status", nullable = false, length = 32)
    private String status = "NOT_TRAINED";

    @Builder.Default
    @Column(name = "feature_schema_version", nullable = false, length = 32)
    private String featureSchemaVersion = "v1.0";

    @Builder.Default
    @Column(name = "training_samples", nullable = false)
    private Integer trainingSamples = 0;

    @Column(name = "training_window_start")
    private LocalDateTime trainingWindowStart;

    @Column(name = "training_window_end")
    private LocalDateTime trainingWindowEnd;

    @Builder.Default
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "metrics_json", nullable = false, columnDefinition = "jsonb")
    private String metricsJson = "{}";

    @Column(name = "artifact_path", length = 500)
    private String artifactPath;

    @Builder.Default
    @Column(name = "is_active", nullable = false)
    private Boolean isActive = false;

    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @Column(name = "trained_at")
    private LocalDateTime trainedAt;

    @PrePersist
    protected void onCreate() {
        if (createdAt == null) {
            createdAt = LocalDateTime.now();
        }
        if (algorithm == null) {
            algorithm = "ISOLATION_FOREST";
        }
        if (status == null) {
            status = "NOT_TRAINED";
        }
        if (featureSchemaVersion == null) {
            featureSchemaVersion = "v1.0";
        }
        if (metricsJson == null) {
            metricsJson = "{}";
        }
    }
}
