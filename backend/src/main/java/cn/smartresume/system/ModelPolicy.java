package cn.smartresume.system;

import cn.smartresume.common.Business;
import com.fasterxml.jackson.databind.JsonNode;
import java.util.*;
import org.slf4j.MDC;
import org.springframework.stereotype.Component;

import static cn.smartresume.common.Problem.require;

/** 版本只在启动任务时解析。密钥、模型地址永远留在 AI 服务运行环境。 */
@Component
public class ModelPolicy {
    public static final Set<String> SCENARIOS=Set.of("intent_router","planner","agent","knowledge");
    private final Business b;
    public ModelPolicy(Business b) { this.b=b; }

    public record Config(int revision, boolean enabled, int timeoutSeconds, int maxTokens) {}
    public record Snapshot(Map<String,Object> policy, Map<String,Long> prompts, int revision) {}

    public Config config() {
        var rows=b.db.queryForList("""
            SELECT payload parameters,enabled FROM config_versions
            WHERE kind='MODEL' AND code='ENV:CHAT:LLM_MODEL'
            """);
        if(rows.isEmpty()) return new Config(0,true,15,400);
        var row=rows.get(0);
        var p=(JsonNode)b.decode(row.get("parameters"));
        return new Config(p.path("revision").asInt(),Boolean.TRUE.equals(row.get("enabled")),
            p.path("timeoutSeconds").asInt(),p.path("maxTokens").asInt());
    }

    public Snapshot current() {
        var c=config();
        var ids=new HashMap<String,Long>();
        var notes=new HashMap<String,String>();
        for(var row:b.db.queryForList("SELECT id,code scenario,payload->>'$.body' body FROM config_versions WHERE kind='PROMPT' AND enabled=1")) {
            String op=row.get("scenario").toString();
            if(!SCENARIOS.contains(op)) continue;
            ids.put(op,((Number)row.get("id")).longValue());
            notes.put(op,row.get("body").toString().replace("{{scenario}}",op));
        }
        return new Snapshot(Map.of("enabled",c.enabled,"timeout_seconds",c.timeoutSeconds,
                "max_tokens",c.maxTokens,"prompts",notes),ids,c.revision);
    }

    /** 未上报 token 计量时保留 NULL。禁止写入原始输入、模型输出或异常正文。 */
    public void record(Long run, Snapshot snapshot, JsonNode data) {
        String operation=data.path("operation").asText();
        String result=data.path("resultCode").asText();
        String name=data.path("modelName").asText();
        require(SCENARIOS.contains(operation) && Set.of("OK","TIMEOUT","FAILED","CANCELLED").contains(result));
        Long model=null;
        if(name.matches("[A-Za-z0-9_./:-]{1,128}") && !name.toLowerCase(Locale.ROOT).startsWith("sk-")) {
            b.db.update("""
                INSERT INTO config_versions(kind,code,name,payload,enabled)
                VALUES ('MODEL',CONCAT('OBSERVED:CHAT:',?),?,JSON_OBJECT(),0) ON DUPLICATE KEY UPDATE id=id
                """,name,name);
            model=b.db.queryForObject("""
                SELECT id FROM config_versions WHERE kind='MODEL' AND code=CONCAT('OBSERVED:CHAT:',?)
                """,Long.class,name);
        }
        b.db.update("""
            INSERT INTO activity_logs(run_id,trace_id,model_config_id,prompt_id,operation,input_tokens,output_tokens,duration_ms,result_code)
            VALUES(?,?,?,?,?,?,?,?,?)
            """,run,MDC.get("traceId"),model,snapshot.prompts.get(operation),operation,count(data,"inputTokens"),
            count(data,"outputTokens"),count(data,"durationMs"),result);
    }
    private Integer count(JsonNode data,String key) {
        var n=data.path(key);
        if(n.isMissingNode() || n.isNull()) return null;
        require(n.isIntegralNumber() && n.canConvertToInt() && n.intValue()>=0);
        return n.intValue();
    }
}
