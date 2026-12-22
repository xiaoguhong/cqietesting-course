# RuoYi-Cloud 7 个微服务共用一个运行时镜像，通过 SERVICE 环境变量选择启动模块
# 这样只需一次 Maven 构建，避免在本机重复构建 7 次

FROM maven:3.9.9-eclipse-temurin-8 AS build
WORKDIR /src
COPY backend/ ./
RUN mvn -B -q -DskipTests clean package

FROM eclipse-temurin:8-jre-jammy
WORKDIR /app
ENV TZ=Asia/Shanghai \
    JAVA_OPTS="-Xms256m -Xmx768m -Dfile.encoding=UTF-8 -Duser.timezone=Asia/Shanghai"

COPY --from=build /src/ruoyi-auth/target/ruoyi-auth /app/ruoyi-auth
COPY --from=build /src/ruoyi-gateway/target/ruoyi-gateway /app/ruoyi-gateway
COPY --from=build /src/ruoyi-modules/ruoyi-system/target/ruoyi-system /app/ruoyi-system
COPY --from=build /src/ruoyi-modules/ruoyi-gen/target/ruoyi-gen /app/ruoyi-gen
COPY --from=build /src/ruoyi-modules/ruoyi-job/target/ruoyi-job /app/ruoyi-job
COPY --from=build /src/ruoyi-modules/ruoyi-file/target/ruoyi-file /app/ruoyi-file
COPY --from=build /src/ruoyi-visual/ruoyi-monitor/target/ruoyi-visual-monitor /app/ruoyi-visual-monitor
COPY entrypoint.sh /usr/local/bin/entrypoint.sh
RUN chmod +x /usr/local/bin/entrypoint.sh && mkdir -p /home/ruoyi/uploadPath

EXPOSE 8080 9100 9200 9201 9202 9203 9300
ENTRYPOINT ["/usr/local/bin/entrypoint.sh"]
