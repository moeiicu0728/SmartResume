package cn.smartresume.agent;

import org.springframework.context.annotation.Profile;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.scheduling.annotation.EnableScheduling;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

/** 助手导出的 PDF 只是临时附件。旧版本、消息和任务元数据不参与清理。 */
@Component
@EnableScheduling
@Profile("!local-seed & !docker-demo & !bootstrap-admin")
public class ExportCache {
    private final JdbcTemplate db;

    public ExportCache(JdbcTemplate db) {
        this.db = db;
    }

    @Scheduled(initialDelayString = "PT10M", fixedDelayString = "PT10M")
    public void expire() {
        db.update("""
            UPDATE agent_runs SET result_json=JSON_REMOVE(result_json,'$.pdf')
            WHERE status='SUCCEEDED' AND task_type='CHAT'
              AND finished_at <= UTC_TIMESTAMP(3) - INTERVAL 24 HOUR
              AND JSON_CONTAINS_PATH(result_json,'one','$.pdf')
            ORDER BY finished_at, id LIMIT 200
            """);
    }
}
