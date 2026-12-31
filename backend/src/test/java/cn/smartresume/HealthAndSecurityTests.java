package cn.smartresume;

import static org.assertj.core.api.Assertions.assertThat;
import static org.mockito.Mockito.when;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import cn.smartresume.system.SchemaMapper;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.nimbusds.jose.JWSAlgorithm;
import com.nimbusds.jose.JWSHeader;
import com.nimbusds.jose.crypto.MACSigner;
import com.nimbusds.jwt.JWTClaimsSet;
import com.nimbusds.jwt.SignedJWT;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.time.Instant;
import java.util.Date;
import java.util.List;
import java.util.UUID;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.context.bean.override.mockito.MockitoBean;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties="catalog.bootstrap=false")
@AutoConfigureMockMvc
class HealthAndSecurityTests {
    private static final String SECRET = UUID.randomUUID() + "-" + UUID.randomUUID();
    private static final String TOKEN = UUID.randomUUID() + "-" + UUID.randomUUID();
    private static HttpServer ai;
    private static volatile boolean available;
    @Autowired MockMvc mockMvc;
    @Autowired ObjectMapper json;
    @MockitoBean SchemaMapper schema;
    @MockitoBean cn.smartresume.account.AccountMapper accounts;

    @DynamicPropertySource
    static void testConfig(DynamicPropertyRegistry registry) throws IOException {
        // 测试专用的本地 HTTP 替身，校验 Java 发出的真实请求头。
        ai = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
        ai.createContext("/internal/v1/health", exchange -> {
            try (exchange) {
                var headers = exchange.getRequestHeaders();
                if (!available || !TOKEN.equals(headers.getFirst("X-Internal-Token"))) {
                    exchange.sendResponseHeaders(503, -1);
                    return;
                }
                var body = """
                        {"code":"OK","data":{"status":"UP"},"traceId":"%s"}
                        """.formatted(headers.getFirst("X-Trace-Id")).getBytes(StandardCharsets.UTF_8);
                exchange.getResponseHeaders().add("Content-Type", "application/json");
                exchange.sendResponseHeaders(200, body.length);
                exchange.getResponseBody().write(body);
            }
        });
        ai.start();
        registry.add("smart-resume.ai-base-url", () -> "http://127.0.0.1:" + ai.getAddress().getPort());
        registry.add("smart-resume.jwt-secret", () -> SECRET);
        registry.add("smart-resume.internal-token", () -> TOKEN);
        registry.add("spring.datasource.username", () -> "test");
        registry.add("spring.datasource.password", () -> SECRET);
    }

    @BeforeEach
    void reset() {
        available = true;
        when(schema.baselineInstalled()).thenReturn(1);
    }

    @AfterAll
    static void close() {
        ai.stop(0);
    }

    @Test
    void liveGeneratesFreshTraceAndDoesNotCache() throws Exception {
        var response = mockMvc.perform(get("/api/v1/health").header("X-Trace-Id", "untrusted"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.code").value("OK"))
                .andExpect(jsonPath("$.data.status").value("UP"))
                .andExpect(header().string("Cache-Control", "no-store"))
                .andReturn().getResponse();
        String trace = json.readTree(response.getContentAsString()).get("traceId").asText();
        assertThat(UUID.fromString(trace).toString()).isEqualTo(response.getHeader("X-Trace-Id"));
    }

    @Test
    void readinessChecksBothDependencies() throws Exception {
        mockMvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isOk()).andExpect(jsonPath("$.data.database.up").value(true))
                .andExpect(jsonPath("$.data.ai.up").value(true))
                .andExpect(jsonPath("$.data.ai.durationMs").isNumber());
    }

    @Test
    void unavailableDatabaseDoesNotMaskAiOrLeakDetails() throws Exception {
        when(schema.baselineInstalled()).thenThrow(new IllegalStateException(SECRET));
        var res = mockMvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isServiceUnavailable())
                .andExpect(jsonPath("$.code").value("DEPENDENCY_UNAVAILABLE"))
                .andExpect(jsonPath("$.data.database.up").value(false))
                .andExpect(jsonPath("$.data.ai.up").value(true)).andReturn().getResponse();
        assertThat(res.getContentAsString()).doesNotContain(SECRET, TOKEN);
    }

    @Test
    void missingBaselineIsNotReady() throws Exception {
        when(schema.baselineInstalled()).thenReturn(0);
        mockMvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.data.status").value("DOWN"));
    }

    @Test
    void unavailableAiDoesNotBreakLiveness() throws Exception {
        available = false;
        mockMvc.perform(get("/api/v1/health/ready"))
                .andExpect(status().isServiceUnavailable()).andExpect(jsonPath("$.data.ai.up").value(false))
                .andExpect(jsonPath("$.data.database.up").value(true));
        mockMvc.perform(get("/api/v1/health")).andExpect(status().isOk());
    }

    @Test
    void requiresBearerTokenOutsidePublicGet() throws Exception {
        mockMvc.perform(post("/api/v1/health")).andExpect(status().isUnauthorized());
        mockMvc.perform(get("/api/v1/me")).andExpect(status().isUnauthorized())
                .andExpect(jsonPath("$.code").value("UNAUTHORIZED")).andExpect(jsonPath("$.traceId").isString());
        mockMvc.perform(get("/api/v1/me").header("Authorization", "Bearer invalid"))
                .andExpect(status().isUnauthorized()).andExpect(jsonPath("$.code").value("UNAUTHORIZED"));
    }

    @Test
    void validatesRoleIssuerAndExpiryBeforeRouting() throws Exception {
        String url = "/api/v1/admin/test-only";
        when(accounts.activeRole(1,0)).thenReturn("USER","ADMIN");
        mockMvc.perform(get(url).header("Authorization", jwt("USER", "smart-resume", 60)))
                .andExpect(status().isForbidden()).andExpect(jsonPath("$.code").value("FORBIDDEN"));
        mockMvc.perform(get(url).header("Authorization", jwt("ADMIN", "smart-resume", 60)))
                .andExpect(status().isNotFound()).andExpect(jsonPath("$.code").value("NOT_FOUND"));
        mockMvc.perform(get(url).header("Authorization", jwt("ADMIN", "wrong", 60)))
                .andExpect(status().isUnauthorized());
        mockMvc.perform(get(url).header("Authorization", jwt("ADMIN", "smart-resume", -300)))
                .andExpect(status().isUnauthorized());
    }

    private String jwt(String role, String issuer, int seconds) throws Exception {
        var claims = new JWTClaimsSet.Builder().subject("1").issuer(issuer)
                .claim("tokenVersion",0).claim("roles", List.of(role)).expirationTime(Date.from(Instant.now().plusSeconds(seconds))).build();
        var jwt = new SignedJWT(new JWSHeader(JWSAlgorithm.HS256), claims);
        jwt.sign(new MACSigner(SECRET));
        return "Bearer " + jwt.serialize();
    }
}
