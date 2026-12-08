package com.sentinelguard.entity;

import jakarta.persistence.*;
import lombok.*;
import org.hibernate.annotations.JdbcTypeCode;
import org.hibernate.annotations.UuidGenerator;
import org.hibernate.type.SqlTypes;

import java.time.LocalDateTime;
import java.util.UUID;

@Entity
@Table(name = "behavioral_feature_windows")
@Getter
@Setter
@NoArgsConstructor
@AllArgsConstructor
@Builder
@ToString(exclude = {"device", "employee"})
public class BehavioralFeatureWindow {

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

    @Column(name = "window_start", nullable = false)
    private LocalDateTime windowStart;

    @Column(name = "window_end", nullable = false)
    private LocalDateTime windowEnd;

    @Builder.Default
    @Column(name = "window_size_minutes", nullable = false)
    private Integer windowSizeMinutes = 15;

    @Builder.Default
    @Column(name = "event_count", nullable = false)
    private Integer eventCount = 0;

    @Builder.Default
    @Column(name = "feature_schema_version", nullable = false, length = 32)
    private String featureSchemaVersion = "v1.0";

    @Builder.Default
    @JdbcTypeCode(SqlTypes.JSON)
    @Column(name = "features_json", nullable = false, columnDefinition = "jsonb")
    private String featuresJson = "{}";

    @Column(name = "created_at", nullable = false, updatable = false)
    private LocalDateTime createdAt;

    @PrePersist
    protected void onCreate() {
        if (createdAt == null) {
            createdAt = LocalDateTime.now();
        }
        if (windowSizeMinutes == null) {
            windowSizeMinutes = 15;
        }
        if (eventCount == null) {
            eventCount = 0;
        }
        if (featureSchemaVersion == null) {
            featureSchemaVersion = "v1.0";
        }
        if (featuresJson == null) {
            featuresJson = "{}";
        }
    }
}
