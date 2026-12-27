package cn.smartresume.config;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Pattern;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties("smart-resume")
public record AppProperties(
        @Pattern(regexp = "https?://[a-zA-Z0-9.-]+(:[0-9]{1,5})?") String aiBaseUrl,
        @Pattern(regexp = "[a-zA-Z0-9_-]{43,128}") String internalToken,
        @Pattern(regexp = "[a-zA-Z0-9_-]{43,128}") String jwtSecret,
        @NotBlank String jwtIssuer) {

    @Override
    public String toString() {
        return "AppProperties[redacted]";
    }
}
