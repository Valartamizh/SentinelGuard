package com.sentinelguard;

import com.sentinelguard.dto.*;
import com.sentinelguard.entity.*;
import com.sentinelguard.repository.*;
import com.sentinelguard.service.*;
import com.sentinelguard.security.JwtService;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.DisplayName;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.time.LocalDateTime;

import static org.hamcrest.Matchers.*;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@SpringBootTest
@AutoConfigureMockMvc
class AiBehavioralAnalysisTests {

    @Autowired private MockMvc mockMvc;
    @Autowired private JwtService jwtService;

    @Autowired private DepartmentService departmentService;
    @Autowired private EmployeeService employeeService;
    @Autowired private EnrollmentTokenService enrollmentTokenService;
    @Autowired private AgentService agentService;
    @Autowired private DeviceRepository deviceRepository;
    @Autowired private EmployeeRepository employeeRepository;
    @Autowired private BehavioralFeatureWindowRepository featureWindowRepository;
    @Autowired private BehavioralBaselineRepository baselineRepository;
    @Autowired private BehavioralAnomalyRepository anomalyRepository;
    @Autowired private AiModelRepository aiModelRepository;

    private Device activeDevice;
    private Employee activeEmployee;
    private String adminJwtToken;

    @BeforeEach
    void setUp() {
        anomalyRepository.deleteAll();
        featureWindowRepository.deleteAll();
        baselineRepository.deleteAll();
        aiModelRepository.deleteAll();

        adminJwtToken = jwtService.generateToken("admin", "ROLE_ADMIN");

        DepartmentResponse dept = departmentService.createDepartment(
                new DepartmentRequest("AI Research " + System.currentTimeMillis() % 10000)
        );

        EmployeeResponse emp = employeeService.createEmployee(
                new EmployeeRequest("EMP-AI-" + System.currentTimeMillis() % 10000, "Alan Turing", dept.getId(), EmployeeStatus.ACTIVE)
        );
        activeEmployee = employeeRepository.findById(emp.getId()).orElseThrow();

        EnrollmentTokenResponse tokenResp = enrollmentTokenService.createEnrollmentToken(
                new EnrollmentTokenCreateRequest(emp.getId())
        );

        AgentEnrollmentResponse enrolled = agentService.enrollDevice(
                new AgentEnrollmentRequest(tokenResp.getEnrollmentToken(), "AI-WORKSTATION-01", "Windows", "10.0.22631", "1.0.0")
        );
        activeDevice = deviceRepository.findById(enrolled.getDeviceId()).orElseThrow();
    }

    @Test
    @DisplayName("AI status requires JWT authentication")
    void testAiStatusRequiresAuth() throws Exception {
        mockMvc.perform(get("/api/v1/admin/ai/status"))
                .andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/v1/admin/ai/status").param("token", adminJwtToken))
                .andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/v1/admin/ai/status").header(HttpHeaders.AUTHORIZATION,
                        "Bearer " + jwtService.generateToken("device", "ROLE_DEVICE")))
                .andExpect(status().isUnauthorized());
    }

    @Test
    @DisplayName("AI status returns valid metrics with active JWT")
    void testAiStatusWithAuth() throws Exception {
        aiModelRepository.save(
                AiModel.builder()
                        .modelVersion("if_v1_test")
                        .algorithm("ISOLATION_FOREST")
                        .status("READY")
                        .trainingSamples(50)
                        .isActive(true)
                        .metricsJson("{\"n_estimators\": 100}")
                        .build()
        );

        mockMvc.perform(get("/api/v1/admin/ai/status")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + adminJwtToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.status", is("READY")))
                .andExpect(jsonPath("$.activeModelVersion", is("if_v1_test")))
                .andExpect(jsonPath("$.algorithm", is("ISOLATION_FOREST")))
                .andExpect(jsonPath("$.trainingSamples", is(50)));
    }

    @Test
    @DisplayName("Query anomalies with score and classification filtering")
    void testQueryAnomalies() throws Exception {
        BehavioralAnomaly anomaly = anomalyRepository.save(
                BehavioralAnomaly.builder()
                        .device(activeDevice)
                        .employee(activeEmployee)
                        .windowStart(LocalDateTime.now().minusHours(1))
                        .windowEnd(LocalDateTime.now().minusMinutes(45))
                        .anomalyScore(new BigDecimal("84.50"))
                        .classification("ANOMALOUS")
                        .severity("HIGH")
                        .detector("ISOLATION_FOREST")
                        .confidenceStatus("SUFFICIENT_DATA")
                        .reasonsJson("[{\"feature\":\"process_start_count\",\"observedValue\":45.0,\"baselineValue\":5.0}]")
                        .build()
        );

        mockMvc.perform(get("/api/v1/admin/ai/anomalies")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + adminJwtToken)
                        .param("minScore", "80.0")
                        .param("classification", "ANOMALOUS"))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.content", hasSize(1)))
                .andExpect(jsonPath("$.content[0].id", is(anomaly.getId().toString())))
                .andExpect(jsonPath("$.content[0].anomalyScore", is(84.5)))
                .andExpect(jsonPath("$.content[0].deviceCode", is(activeDevice.getDeviceCode())))
                .andExpect(jsonPath("$.content[0].employeeName", is("Alan Turing")));
    }

    @Test
    @DisplayName("Retrieve anomaly by ID with explainability reasons")
    void testGetAnomalyById() throws Exception {
        BehavioralAnomaly anomaly = anomalyRepository.save(
                BehavioralAnomaly.builder()
                        .device(activeDevice)
                        .employee(activeEmployee)
                        .windowStart(LocalDateTime.now().minusHours(2))
                        .windowEnd(LocalDateTime.now().minusHours(1))
                        .anomalyScore(new BigDecimal("78.00"))
                        .classification("ANOMALOUS")
                        .severity("HIGH")
                        .detector("BEHAVIORAL_RULE")
                        .reasonsJson("[{\"type\":\"BEHAVIORAL_RULE\",\"feature\":\"usb_connect_count\",\"description\":\"Unusual USB connection detected\"}]")
                        .build()
        );

        mockMvc.perform(get("/api/v1/admin/ai/anomalies/" + anomaly.getId())
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + adminJwtToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.id", is(anomaly.getId().toString())))
                .andExpect(jsonPath("$.detector", is("BEHAVIORAL_RULE")))
                .andExpect(jsonPath("$.reasons[0].feature", is("usb_connect_count")));
    }

    @Test
    @DisplayName("Device behavioral profile returns baseline and cold-start status")
    void testGetDeviceBehavior() throws Exception {
        baselineRepository.save(
                BehavioralBaseline.builder()
                        .entityType("DEVICE")
                        .entityId(activeDevice.getId())
                        .status("ACTIVE")
                        .sampleCount(15)
                        .metricsJson("{\"process_start_count\":{\"median\":4.0,\"mad\":1.0}}")
                        .build()
        );

        mockMvc.perform(get("/api/v1/admin/ai/devices/" + activeDevice.getId() + "/behavior")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + adminJwtToken))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$.entityId", is(activeDevice.getId().toString())))
                .andExpect(jsonPath("$.confidenceStatus", is("ACTIVE")))
                .andExpect(jsonPath("$.sampleCount", is(15)))
                .andExpect(jsonPath("$.baselineMetrics.process_start_count.median", is(4.0)));
    }
}
