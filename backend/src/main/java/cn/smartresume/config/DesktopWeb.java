package cn.smartresume.config;

import org.springframework.context.annotation.*;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.web.servlet.config.annotation.*;

/** 桌面版由同一个回环端口提供编译后的前端。API 继续使用既有鉴权链。 */
@Configuration
@Profile("desktop")
public class DesktopWeb implements WebMvcConfigurer {
    private static final String[] PAGES={"/","/login","/register","/dashboard","/status","/settings",
        "/admin/*","/resumes","/resumes/*/edit","/jobs","/tracking","/diagnosis","/polish","/assistant",
        "/match","/history","/reports/*","/workspace"};

    @Bean @Order(1)
    SecurityFilterChain desktop(HttpSecurity http) throws Exception {
        return http.securityMatchers(m->m.requestMatchers(HttpMethod.GET,PAGES)
                .requestMatchers(HttpMethod.GET,"/assets/**","/brand/**","/index.html","/mark.svg","/system.svg","/third-party-licenses.txt"))
            .authorizeHttpRequests(r->r.anyRequest().permitAll())
            .headers(h->h.contentSecurityPolicy(p->p.policyDirectives(
                "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; object-src 'none'; base-uri 'self'; frame-ancestors 'none'")))
            .build();
    }
    @Override public void addViewControllers(ViewControllerRegistry registry) {
        for(String path:PAGES) registry.addViewController(path).setViewName("forward:/index.html");
    }
}
