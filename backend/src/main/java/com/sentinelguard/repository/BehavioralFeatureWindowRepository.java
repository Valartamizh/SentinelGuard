package com.sentinelguard.repository;

import com.sentinelguard.entity.BehavioralFeatureWindow;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.time.LocalDateTime;
import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface BehavioralFeatureWindowRepository extends JpaRepository<BehavioralFeatureWindow, UUID> {

    @Query("SELECT w FROM BehavioralFeatureWindow w WHERE w.device.id = :deviceId AND w.windowStart = :start AND w.windowEnd = :end")
    Optional<BehavioralFeatureWindow> findByDeviceAndWindowRange(
            @Param("deviceId") UUID deviceId,
            @Param("start") LocalDateTime start,
            @Param("end") LocalDateTime end
    );

    @Query("SELECT w FROM BehavioralFeatureWindow w WHERE w.device.id = :deviceId ORDER BY w.windowStart DESC")
    List<BehavioralFeatureWindow> findRecentByDeviceId(@Param("deviceId") UUID deviceId, Pageable pageable);

    long countByDeviceId(UUID deviceId);
}
