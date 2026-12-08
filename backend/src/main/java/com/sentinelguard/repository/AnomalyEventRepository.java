package com.sentinelguard.repository;

import com.sentinelguard.entity.AnomalyEvent;
import com.sentinelguard.entity.EndpointEvent;
import org.springframework.data.domain.Pageable;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.UUID;

@Repository
public interface AnomalyEventRepository extends JpaRepository<AnomalyEvent, UUID> {

    @Query("SELECT ae.event FROM AnomalyEvent ae " +
           "JOIN FETCH ae.event.device d " +
           "WHERE ae.anomaly.id = :anomalyId " +
           "ORDER BY ae.event.occurredAt ASC")
    List<EndpointEvent> findEventsByAnomalyId(@Param("anomalyId") UUID anomalyId, Pageable pageable);
}
