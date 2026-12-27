FROM maven:3.9-eclipse-temurin-17 AS build
WORKDIR /app
COPY pom.xml ./
COPY src ./src
RUN --mount=type=cache,target=/root/.m2 mvn -B -ntp clean verify

FROM eclipse-temurin:17-jre-jammy
WORKDIR /app
COPY --from=build /app/target/smart-resume.jar /app/smart-resume.jar
USER 10001
EXPOSE 8080
ENTRYPOINT ["java", "-XX:MaxRAMPercentage=70.0", "-Dfile.encoding=UTF-8", "-jar", "/app/smart-resume.jar"]
