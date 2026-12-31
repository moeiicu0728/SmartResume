package cn.smartresume.system;

import cn.smartresume.common.ApiResponse;
import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.time.LocalDate;
import java.util.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;

/** 仅管理员可访问。配置更新和审计同事务，已开始的分析继续使用原快照。 */
@RestController
@RequestMapping("/api/v1/admin")
public class SettingsController {
    private final Business b;
    private final ModelPolicy policies;
    private final AiClient ai;
    public SettingsController(Business b,ModelPolicy policies,AiClient ai) {
        this.b=b; this.policies=policies; this.ai=ai;
    }

    // 使用始终存在的基线行作为低频全局配置发布锁，不跨 HTTP 调用。
    private void lock() {
        b.one("SELECT version FROM schema_versions WHERE version=5 FOR UPDATE");
    }
    record Model(@NotNull @PositiveOrZero Integer baseRevision,@NotNull Boolean enabled,
                 @Min(1) @Max(15) int timeoutSeconds,@Min(128) @Max(512) int maxTokens) {}
    @GetMapping("/models")
    public ApiResponse<?> models() {
        return ok(Map.of("config",policies.config(),"runtime",ai.runtime()));
    }
    @PutMapping("/models/chat") @Transactional
    public ApiResponse<?> model(@RequestBody @Valid Model form) {
        lock();
        if(policies.config().revision()!=form.baseRevision) throw stale();
        var p=Map.of("timeoutSeconds",form.timeoutSeconds,"maxTokens",form.maxTokens,"revision",form.baseRevision+1);
        b.db.update("""
            INSERT INTO config_versions(kind,code,name,payload,enabled)
            VALUES ('MODEL','ENV:CHAT:LLM_MODEL','LLM_MODEL',?,?) AS incoming
            ON DUPLICATE KEY UPDATE payload=incoming.payload,enabled=incoming.enabled
            """,b.encode(p),form.enabled);
        long id=b.db.queryForObject("""
            SELECT id FROM config_versions WHERE kind='MODEL' AND code='ENV:CHAT:LLM_MODEL'
            """,Long.class);
        b.audit("UPDATE","MODEL",id);
        return ok(policies.config());
    }

    record Prompt(@NotNull String scenario,@Size(min=1,max=400) @NotBlank String body,
                  @NotNull @PositiveOrZero Integer baseVersion) {}
    record Base(@NotNull @PositiveOrZero Integer baseVersion) {}

    @GetMapping("/prompts")
    public ApiResponse<?> prompts() {
        return ok(b.db.queryForList("""
            SELECT CAST(id AS CHAR) id,code scenario,version,payload->>'$.body' body,enabled active,
              DATE_FORMAT(created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt
            FROM config_versions WHERE kind='PROMPT' ORDER BY version DESC,id DESC
            """));
    }
    private void beforePrompt(String scenario,int base) {
        lock();
        var current=b.db.queryForObject("""
            SELECT COALESCE(MAX(version),0) FROM config_versions WHERE kind='PROMPT' AND code=? AND enabled=1
            """,Integer.class,scenario);
        if(current!=base) throw stale();
        b.db.update("UPDATE config_versions SET enabled=0 WHERE kind='PROMPT' AND code=? AND enabled=1",scenario);
    }
    @PostMapping("/prompts") @Transactional
    public ApiResponse<?> prompt(@RequestBody @Valid Prompt p) {
        require(ModelPolicy.SCENARIOS.contains(p.scenario));
        String remaining=p.body.replace("{{scenario}}","");
        require(p.body.replace("{{scenario}}",p.scenario).length()<=400);
        if(remaining.matches("(?is).*(?:[{}<>$@]|https?://|sk-[A-Za-z0-9_-]{8,}|\\d{7,}).*"))
            throw new Problem(400,"BAD_PROMPT","仅支持纯文本及 {{scenario}}，请勿填写链接、个人信息或密钥");
        beforePrompt(p.scenario,p.baseVersion);
        int next=b.db.queryForObject("SELECT COALESCE(MAX(version),0)+1 FROM config_versions WHERE kind='PROMPT' AND code=?",Integer.class,p.scenario);
        long id=b.insert("INSERT INTO config_versions(kind,code,version,payload,enabled) VALUES('PROMPT',?,?,JSON_OBJECT('body',?),1)",p.scenario,next,p.body.strip());
        b.audit("PUBLISH","PROMPT",id);
        return ok(Map.of("id",Long.toString(id),"version",next));
    }
    @PutMapping("/prompts/{id}/activate") @Transactional
    public ApiResponse<?> activatePrompt(@PathVariable long id,@Valid @RequestBody Base form) {
        lock();
        var row=b.one("SELECT code scenario FROM config_versions WHERE kind='PROMPT' AND id=?",id);
        beforePrompt(row.get("scenario").toString(),form.baseVersion);
        b.db.update("UPDATE config_versions SET enabled=1 WHERE kind='PROMPT' AND id=?",id);
        b.audit("ACTIVATE","PROMPT",id);
        return ok(null);
    }
    @DeleteMapping("/prompts/{id}/activation") @Transactional
    public ApiResponse<?> resetPrompt(@PathVariable long id) {
        lock();
        if(b.db.update("UPDATE config_versions SET enabled=0 WHERE kind='PROMPT' AND id=? AND enabled=1",id)!=1) throw stale();
        b.audit("RESET","PROMPT",id);
        return ok(null);
    }

    @GetMapping("/ai-logs")
    public ApiResponse<?> logs(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size,
        @RequestParam(required=false) LocalDate from,@RequestParam(required=false) LocalDate to,
        @RequestParam(required=false) UUID traceId,@RequestParam(required=false) Long modelConfigId,
        @RequestParam(required=false) String resultCode) {
        require(page>=1 && page<=100000 && size>0 && size<=100 && (modelConfigId==null || modelConfigId>0));
        require(from==null || to==null || !from.isAfter(to));
        var filters=new StringBuilder("""
             FROM activity_logs l LEFT JOIN config_versions m ON m.id=l.model_config_id
             LEFT JOIN config_versions p ON p.id=l.prompt_id WHERE l.kind='AI'
            """);
        var args=new ArrayList<Object>();
        if(from!=null) { filters.append(" AND l.created_at>=?"); args.add(from.atStartOfDay()); }
        if(to!=null) { filters.append(" AND l.created_at<?"); args.add(to.plusDays(1).atStartOfDay()); }
        if(traceId!=null) { filters.append(" AND l.trace_id=?"); args.add(traceId.toString()); }
        if(modelConfigId!=null) { filters.append(" AND l.model_config_id=?"); args.add(modelConfigId); }
        if(resultCode!=null) {
            require(Set.of("OK","FAILED","CANCELLED","TIMEOUT").contains(resultCode));
            filters.append(" AND l.result_code=?"); args.add(resultCode);
        }
        var total=b.db.queryForObject("SELECT COUNT(*) "+filters,Long.class,args.toArray());
        args.add(size); args.add((page-1)*size);
        var items=b.db.queryForList("""
            SELECT CAST(l.id AS CHAR) id,l.operation,l.trace_id traceId,m.name model,p.version promptVersion,
              l.input_tokens inputTokens,l.output_tokens outputTokens,l.duration_ms durationMs,l.result_code resultCode,
              DATE_FORMAT(l.created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt
            """+filters+" ORDER BY l.id DESC LIMIT ? OFFSET ?",args.toArray());
        return ok(Map.of("total",total,"items",items,"page",page,"size",size,"models",
            b.db.queryForList("SELECT CAST(id AS CHAR) id,name FROM config_versions WHERE kind='MODEL' AND code LIKE 'OBSERVED:%' ORDER BY id DESC")));
    }
}
