package com.sentinelguard.repository;

import com.sentinelguard.entity.AiModel;
import org.springframework.data.jpa.repository.JpaRepository;
import org.springframework.data.jpa.repository.Query;
import org.springframework.data.repository.query.Param;
import org.springframework.stereotype.Repository;

import java.util.List;
import java.util.Optional;
import java.util.UUID;

@Repository
public interface AiModelRepository extends JpaRepository<AiModel, UUID> {

    Optional<AiModel> findByModelVersion(String modelVersion);

    @Query("SELECT m FROM AiModel m WHERE m.algorithm = :algorithm AND m.isActive = true ORDER BY m.trainedAt DESC")
    List<AiModel> findActiveModelsByAlgorithm(@Param("algorithm") String algorithm);

    default Optional<AiModel> findFirstActiveModel(String algorithm) {
        List<AiModel> list = findActiveModelsByAlgorithm(algorithm);
        return list.isEmpty() ? Optional.empty() : Optional.of(list.get(0));
    }

    List<AiModel> findAllByOrderByCreatedAtDesc();
}
