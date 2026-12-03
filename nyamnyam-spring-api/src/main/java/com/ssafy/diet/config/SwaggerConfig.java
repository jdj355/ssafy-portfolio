package com.ssafy.diet.config;

import io.swagger.v3.oas.models.OpenAPI;
import io.swagger.v3.oas.models.info.Info;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class SwaggerConfig {
    @Bean
    public OpenAPI openAPI() {
        return new OpenAPI().info(new Info()
                .title("냠냠코치 API")
                .version("1.0.0")
                .description("김태현 전동재 냠냠 관통프로젝트"));
    }
}
