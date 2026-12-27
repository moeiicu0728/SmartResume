package cn.smartresume;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class SmartResumeApplication {
    public static void main(String[] args) {
        var app = SpringApplication.run(SmartResumeApplication.class, args);
        if (app.getEnvironment().matchesProfiles("local-seed","docker-demo","bootstrap-admin")) app.close();
    }
}
