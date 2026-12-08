package com.sentinelguard.repository;

import com.sentinelguard.entity.BehavioralBaseline;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.Optional;
import java.util.UUID;

@Repository
public interface BehavioralBaselineRepository extends JpaRepository<BehavioralBaseline, UUID> {

    @Query("SELECT b FROM BehavioralBaseline b WHERE b.entityType = :entityType AND b.entityId = :entityId AND b.windowSizeMinutes = :windowSizeMinutes")
    Optional<BehavioralBaseline> findByEntity(
            @Param("entityType") String entityType,
            @Param("entityId") UUID entityId,
            @Param("windowSizeMinutes") Integer windowSizeMinutes
    );

    @Query("SELECT b FROM BehavioralBaseline b WHERE b.entityType = 'GLOBAL' AND b.windowSizeMinutes = :windowSizeMinutes")
    Optional<BehavioralBaseline> findGlobalBaseline(@Param("windowSizeMinutes") Integer windowSizeMinutes);

    long countByStatus(String status);
}
