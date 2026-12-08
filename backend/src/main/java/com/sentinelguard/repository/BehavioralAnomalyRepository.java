package com.sentinelguard.repository;

import com.sentinelguard.entity.BehavioralAnomaly;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.JpaSpecificationExecutor;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface BehavioralAnomalyRepository extends JpaRepository<BehavioralAnomaly, UUID>, JpaSpecificationExecutor<BehavioralAnomaly> {

    @Query("SELECT a FROM BehavioralAnomaly a " +
           "JOIN FETCH a.device d " +
           "LEFT JOIN FETCH a.employee e " +
           "LEFT JOIN FETCH e.department dep " +
           "WHERE a.id = :id")
    Optional<BehavioralAnomaly> findByIdWithDetails(@Param("id") UUID id);

    @Query("SELECT a FROM BehavioralAnomaly a " +
           "JOIN FETCH a.device d " +
           "LEFT JOIN FETCH a.employee e " +
           "LEFT JOIN FETCH e.department dep " +
           "WHERE a.device.id = :deviceId " +
           "ORDER BY a.anomalyScore DESC, a.detectedAt DESC")
    List<BehavioralAnomaly> findTopAnomaliesByDeviceId(@Param("deviceId") UUID deviceId, Pageable pageable);

    @Query("SELECT a FROM BehavioralAnomaly a " +
           "JOIN FETCH a.device d " +
           "LEFT JOIN FETCH a.employee e " +
           "LEFT JOIN FETCH e.department dep " +
           "WHERE a.employee.id = :employeeId " +
           "ORDER BY a.anomalyScore DESC, a.detectedAt DESC")
    List<BehavioralAnomaly> findTopAnomaliesByEmployeeId(@Param("employeeId") UUID employeeId, Pageable pageable);

    long countByClassification(String classification);

    long countBySeverity(String severity);
}
