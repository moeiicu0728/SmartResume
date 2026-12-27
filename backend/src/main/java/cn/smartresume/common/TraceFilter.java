package cn.smartresume.common;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.util.UUID;
import org.slf4j.MDC;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class TraceFilter extends OncePerRequestFilter {
    @Override
    protected void doFilterInternal(HttpServletRequest request, HttpServletResponse response,
                                    FilterChain chain) throws ServletException, IOException {
        // 公网请求的跟踪号由业务入口生成，内部调用沿用该值。
        String trace = UUID.randomUUID().toString();
        response.setHeader("X-Trace-Id", trace);
        response.setHeader("Cache-Control", "no-store");
        try (var ignored = MDC.putCloseable("traceId", trace)) {
            chain.doFilter(request, response);
        } finally {
            // 只记录路由模板，不记录查询参数、正文、邮箱或令牌。
            var pattern = request.getAttribute(org.springframework.web.servlet.HandlerMapping.BEST_MATCHING_PATTERN_ATTRIBUTE);
            if (!request.getMethod().equals("GET") || response.getStatus() >= 400)
                org.slf4j.LoggerFactory.getLogger(TraceFilter.class).info("method={} route={} status={} traceId={}",
                        request.getMethod(),pattern,response.getStatus(),trace);
        }
    }
}
