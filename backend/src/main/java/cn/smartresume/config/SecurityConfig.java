package cn.smartresume.config;

import cn.smartresume.common.ApiResponse;
import com.fasterxml.jackson.databind.ObjectMapper;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import javax.crypto.spec.SecretKeySpec;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpMethod;
import org.springframework.http.MediaType;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.oauth2.core.DelegatingOAuth2TokenValidator;
import org.springframework.security.oauth2.jose.jws.MacAlgorithm;
import org.springframework.security.oauth2.jwt.*;
import org.springframework.security.oauth2.server.resource.authentication.JwtAuthenticationConverter;
import org.springframework.security.oauth2.server.resource.authentication.JwtGrantedAuthoritiesConverter;
import org.springframework.security.web.AuthenticationEntryPoint;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.access.AccessDeniedHandler;
import org.springframework.util.StringUtils;

@Configuration
public class SecurityConfig {
    @Bean
    JwtDecoder jwtDecoder(AppProperties properties, cn.smartresume.account.AccountMapper accounts) {
        var key = new SecretKeySpec(properties.jwtSecret().getBytes(StandardCharsets.UTF_8), "HmacSHA256");
        var decoder = NimbusJwtDecoder.withSecretKey(key).macAlgorithm(MacAlgorithm.HS256).build();
        decoder.setJwtValidator(new DelegatingOAuth2TokenValidator<>(
                JwtValidators.createDefaultWithIssuer(properties.jwtIssuer()),
                new JwtClaimValidator<String>("sub", StringUtils::hasText),
                new JwtClaimValidator<>("exp", java.util.Objects::nonNull),
                new JwtTimestampValidator(java.time.Duration.ZERO)));
        return token -> {
            Jwt jwt = decoder.decode(token);
            if (jwt.getSubject().matches("[1-9][0-9]{0,17}") && jwt.getClaim("tokenVersion") instanceof Number v) {
                String role;
                try { role = accounts.activeRole(Long.parseLong(jwt.getSubject()),v.longValue()); }
                catch (org.springframework.dao.DataAccessException ex) { throw new JwtException("服务暂不可用"); }
                if (role != null && java.util.List.of(role).equals(jwt.getClaim("roles"))) return jwt;
            }
            throw new BadJwtException("凭证已失效");
        };
    }

    @Bean
    SecurityFilterChain security(HttpSecurity http, ObjectMapper mapper) throws Exception {
        AuthenticationEntryPoint unauthorized = (req, res, ex) -> {
            if (ex instanceof org.springframework.security.authentication.AuthenticationServiceException) {
                error(mapper,res,503,"DEPENDENCY_UNAVAILABLE","身份服务暂不可用");
                return;
            }
            res.setHeader("WWW-Authenticate", "Bearer");
            error(mapper, res, 401, "UNAUTHORIZED", "请先登录或更新凭证");
        };
        AccessDeniedHandler forbidden = (req, res, ex) ->
                error(mapper, res, 403, "FORBIDDEN", "无权访问此资源");
        var roles = new JwtGrantedAuthoritiesConverter();
        roles.setAuthoritiesClaimName("roles");
        roles.setAuthorityPrefix("ROLE_");
        var converter = new JwtAuthenticationConverter();
        converter.setJwtGrantedAuthoritiesConverter(roles);
        return http
                // 仅使用显式 Authorization 头，无 cookie 或会话认证。
                .csrf(AbstractHttpConfigurer::disable)
                .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
                .authorizeHttpRequests(rules -> rules
                        .requestMatchers(HttpMethod.POST, "/api/v1/auth/register", "/api/v1/auth/login").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/v1/health", "/api/v1/health/ready").permitAll()
                        .requestMatchers("/api/v1/admin/**").hasRole("ADMIN")
                        .requestMatchers("/api/v1/**").authenticated()
                        .anyRequest().denyAll())
                .exceptionHandling(errors -> errors.authenticationEntryPoint(unauthorized)
                        .accessDeniedHandler(forbidden))
                .oauth2ResourceServer(oauth -> oauth.authenticationEntryPoint(unauthorized)
                        .accessDeniedHandler(forbidden).jwt(jwt -> jwt.jwtAuthenticationConverter(converter)))
                .build();
    }

    private void error(ObjectMapper mapper, HttpServletResponse response, int status,
                       String code, String message) throws IOException {
        response.setStatus(status);
        response.setContentType(MediaType.APPLICATION_JSON_VALUE);
        response.setCharacterEncoding(StandardCharsets.UTF_8.name());
        mapper.writeValue(response.getOutputStream(), ApiResponse.of(code, message, null));
    }
}
