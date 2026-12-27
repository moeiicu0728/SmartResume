package cn.smartresume.system;

import cn.smartresume.common.ApiResponse;
import java.util.Map;
import java.util.concurrent.TimeUnit;
import java.util.function.BooleanSupplier;
import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.slf4j.MDC;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/v1/health")
public class HealthController {
    private static final Logger log = LoggerFactory.getLogger(HealthController.class);
    private final SchemaMapper schema;
    private final AiClient ai;

    public HealthController(SchemaMapper schema, AiClient ai) {
        this.schema = schema;
        this.ai = ai;
    }

    @GetMapping
    public ApiResponse<Map<String, String>> live() {
        return ApiResponse.ok(Map.of("status", "UP"));
    }

    @GetMapping("/ready")
    public ResponseEntity<ApiResponse<Readiness>> ready() {
        Probe database = check("mysql", () -> schema.baselineInstalled() == 1);
        Probe service = check("fastapi", ai::healthy);
        boolean ok = database.up() && service.up();
        var data = new Readiness(ok ? "UP" : "DOWN", database, service);
        return ok ? ResponseEntity.ok(ApiResponse.ok(data)) : ResponseEntity.status(503)
                .body(ApiResponse.of("DEPENDENCY_UNAVAILABLE", "部分依赖不可用", data));
    }

    private Probe check(String name, BooleanSupplier test) {
        long start = System.nanoTime();
        boolean up;
        try {
            up = test.getAsBoolean();
        } catch (RuntimeException ex) {
            // 依赖故障互不遮蔽，对外只返回状态和耗时。
            log.warn("依赖不可用 service={} traceId={} type={}", name, MDC.get("traceId"),
                    ex.getClass().getSimpleName());
            up = false;
        }
        return new Probe(up, TimeUnit.NANOSECONDS.toMillis(System.nanoTime() - start));
    }

    public record Probe(boolean up, long durationMs) {}
    public record Readiness(String status, Probe database, Probe ai) {}
}
