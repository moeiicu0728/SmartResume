package cn.smartresume.agent;

import cn.smartresume.common.*;
import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;
import static cn.smartresume.common.Pages.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import cn.smartresume.system.AiClient;
import cn.smartresume.system.ModelPolicy;
import cn.smartresume.system.PersonalModels;
import cn.smartresume.resume.ResumeMapper;
import cn.smartresume.jobs.CatalogMapper;
import cn.smartresume.jobs.MatchContext;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.http.ResponseEntity;
import org.slf4j.MDC;

@RestController
@RequestMapping("/api/v1")
public class AssistantController {
    private final Business b;
    private final ConversationMemory memory;
    private final AiClient ai;
    private final ResumeMapper resumes;
    private final CatalogMapper jobs;
    private final TransactionTemplate tx;
    private final ModelPolicy policies;
    private final PersonalModels models;
    public AssistantController(Business b,AiClient ai,ResumeMapper resumes,CatalogMapper jobs,TransactionTemplate tx,ConversationMemory memory,ModelPolicy policies,PersonalModels models) {
        this.models=models;
        this.policies=policies;
        this.memory=memory;
        this.b=b;this.ai=ai;this.resumes=resumes;this.jobs=jobs;this.tx=tx;
    }
    record Title(@NotBlank @Size(max=80) String title) {}
    record Ask(@NotBlank @Size(max=4000) String message,@NotNull UUID requestKey,
        @Positive Long resumeId,@Positive Long versionId,@Positive Long jobId,
        @Pattern(regexp="parse|skills|diagnose|search|recommend|match|gap|knowledge|polish|compare|export") String goal,
        boolean confirmedExport,boolean clearResume,boolean clearJob) {}

    @GetMapping("/conversations")
    public ApiResponse<?> list() {
        var chats=b.db.queryForList("""
            SELECT CAST(id AS CHAR) id,title,summary,
            (SELECT status FROM agent_runs WHERE conversation_id=conversations.id AND user_id=conversations.user_id ORDER BY id DESC LIMIT 1) lastStatus,
            DATE_FORMAT(updated_at,'%Y-%m-%dT%H:%i:%s.%fZ') updatedAt
            FROM conversations WHERE user_id=? ORDER BY updated_at DESC,id DESC LIMIT 60
            """,uid());
        for(var row:chats) {
            var saved=memory.read(row.remove("summary"));
            for(String key:List.of("resumeId","versionId","jobId")) if(saved.hasNonNull(key)) row.put(key,saved.get(key).asText());
            var task=saved.path("checkpoint").path("memory");
            var last=row.remove("lastStatus");
            if(task.isObject()) {
                row.put("taskStatus",last);
                row.put("step",task.path("step").asInt());
                row.put("summarized",!task.path("summary").asText().isBlank());
            }
            var messages=b.db.queryForList("""
                SELECT CONCAT(a.id,'-',m.n) id,IF(m.n=0,'user','assistant') role,
                  IF(m.n=0,a.question,a.answer) text,CAST(a.id AS CHAR) runId,
                  DATE_FORMAT(IF(m.n=0,a.created_at,COALESCE(a.finished_at,a.updated_at)),'%Y-%m-%dT%H:%i:%s.%fZ') createdAt,
                  IF(m.n=1,CASE a.status WHEN 'SUCCEEDED' THEN 'complete'
                    WHEN 'CANCELLED' THEN 'cancelled' WHEN 'WAITING_INPUT' THEN 'waiting' ELSE 'error' END,NULL) status,
                  IF(m.n=1 AND a.status='SUCCEEDED' AND r.status!='ARCHIVED'
                     AND a.finished_at > UTC_TIMESTAMP(3) - INTERVAL 24 HOUR
                     AND JSON_CONTAINS_PATH(a.result_json,'one','$.pdf'),CAST(a.id AS CHAR),NULL) exportId
                FROM agent_runs a CROSS JOIN (SELECT 0 n UNION ALL SELECT 1) m
                LEFT JOIN resume_versions v ON a.version_id=v.id AND a.user_id=v.user_id
                LEFT JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
                WHERE a.conversation_id=? AND a.user_id=? AND IF(m.n=0,a.question,a.answer) IS NOT NULL
                ORDER BY a.id DESC,m.n DESC LIMIT 40
                """,row.get("id"),uid());
            Collections.reverse(messages);
            row.put("messages",messages);
        }
        return ok(chats);
    }
    @PostMapping("/conversations")
    public ApiResponse<?> create() {
        long id=b.insert("INSERT INTO conversations(user_id,title) VALUES(?,'新对话')",uid());
        return ok(Map.of("id",Long.toString(id)));
    }
    @PatchMapping("/conversations/{id}")
    public ApiResponse<?> rename(@PathVariable long id,@Valid @RequestBody Title t) {
        if(b.db.update("UPDATE conversations SET title=? WHERE id=? AND user_id=?",t.title,id,uid())!=1) throw missing();
        return ok(null);
    }
    @DeleteMapping("/conversations/{id}") @Transactional
    public ApiResponse<?> remove(@PathVariable long id) {
        memory.lockUser();
        memory.lockChat(id);
        b.db.update("DELETE FROM agent_runs WHERE conversation_id=? AND user_id=? AND task_type='CHAT'",id,uid());
        b.db.update("DELETE FROM conversations WHERE id=? AND user_id=?",id,uid());
        return ok(null);
    }

    @DeleteMapping("/conversations/{id}/memory") @Transactional
    public ApiResponse<?> forget(@PathVariable long id) {
        memory.lockUser();
        memory.lockChat(id);
        b.db.update("UPDATE conversations SET summary='{}' WHERE id=? AND user_id=?",id,uid());
        return ok(null);
    }

    private Map<String,Object> snapshot(long chat, Ask q) {
        require((q.resumeId==null)==(q.versionId==null));
        var scope=new HashMap<String,Object>();
        scope.put("user_id",Long.toString(uid()));
        scope.put("session_id",Long.toString(chat));
        scope.put("goal",q.goal);
        scope.put("knowledge",b.db.queryForList("""
            SELECT index_key FROM knowledge_documents WHERE index_status='READY' AND index_key IS NOT NULL
            """,String.class));
        var tools=new ArrayList<>(List.of("search_jobs","retrieve_knowledge"));
        if(q.resumeId!=null) {
            var v=resumes.version(uid(),q.resumeId,q.versionId);
            if(v==null) throw missing();
            scope.put("resume_id",q.resumeId.toString());
            scope.put("version_id",q.versionId.toString());
            scope.put("template",v.get("templateId"));
            if(!"knowledge".equals(q.goal) && !"search".equals(q.goal)) {
                scope.put("resume",b.decode(v.get("content")));
                tools.addAll(List.of("parse_resume","extract_skills","diagnose_resume","match_job",
                        "analyze_skill_gap","compare_resume","polish_resume","verify_resume"));
                if(q.goal==null || "compare".equals(q.goal)) {
                    var previous=b.db.queryForList("""
                        SELECT content FROM resume_versions WHERE user_id=? AND resume_id=? AND version_no=?
                        """,uid(),q.resumeId,((Number)v.get("no")).intValue()-1);
                    if (!previous.isEmpty()) scope.put("previous",b.decode(previous.get(0).get("content")));
                }
                if("UPLOAD".equals(v.get("source"))) {
                    var file=b.one("""
                        SELECT source_format format,source_file payload FROM resumes
                        WHERE user_id=? AND id=? AND source_file IS NOT NULL AND status!='ARCHIVED'
                        """,uid(),q.resumeId);
                    scope.put("file",Base64.getEncoder().encodeToString((byte[])file.get("payload")));
                    scope.put("format",file.get("format"));
                }
            }
        }
        if(q.confirmedExport) {
            require("export".equals(q.goal) && q.versionId!=null);
            tools.add("export_resume");
        }
        scope.put("confirmed_export",q.confirmedExport);
        scope.put("allowed_tools",tools);
        scope.put("persist_memory",true);
        scope.put("messages",List.of(q.message));
        var prefs=b.db.queryForList("SELECT targets,writing_style,memory_enabled,external_ai_enabled FROM users WHERE id=?",uid());
        if(!prefs.isEmpty()){
            var p=prefs.get(0);
            scope.put("external",Boolean.TRUE.equals(p.get("external_ai_enabled")));
            if(Boolean.TRUE.equals(p.get("memory_enabled"))) {
                var preferences=(com.fasterxml.jackson.databind.node.ObjectNode)b.decode(p.get("targets"));
                preferences.put("writingStyle",Objects.toString(p.get("writing_style"),"专业简洁"));
                scope.put("preferences",preferences);
            }
        }
        var candidates=new ArrayList<>(jobs.jobs(page(1,50),uid(),false,"PUBLIC","","",0,"").getRecords());
        if(q.jobId!=null) {
            var selected=jobs.job(uid(),false,q.jobId);
            if(selected==null) throw missing();
            candidates.removeIf(j->q.jobId.toString().equals(j.get("id")));
            candidates.add(0,selected);
            scope.put("job_id",q.jobId.toString());
        }
        scope.put("jobs",candidates.stream().map(j->MatchContext.job(b,j)).toList());
        scope.putAll(MatchContext.inputs(b,MatchContext.policy(b)));
        return scope;
    }

    private record Started(long run, Map<String,Object> context, ModelPolicy.Snapshot policy) {}
    private Started begin(long chat,Ask input,String digest) {
        memory.lockUser();
        if(!b.db.queryForList("SELECT id FROM agent_runs WHERE user_id=? AND request_key=?",
                Long.class,uid(),input.requestKey.toString()).isEmpty())
            throw new Problem(409,"REQUEST_EXISTS","任务已创建，请读取原任务状态");
        var saved=memory.lockChat(chat);
        require((input.resumeId==null)==(input.versionId==null) && !(input.clearResume && input.resumeId!=null)
                && !(input.clearJob && input.jobId!=null));
        // 导出授权和具体版本必须来自本轮显式选择，永不从记忆推断。
        require(!input.confirmedExport || input.versionId!=null);
        Long rid=input.resumeId,vid=input.versionId,jid=input.jobId;
        if(rid==null && !input.clearResume && saved.hasNonNull("resumeId")){
            long last=saved.get("resumeId").asLong(),v=saved.path("versionId").asLong();
            if(resumes.version(uid(),last,v)!=null){rid=last;vid=v;}
        }
        if(jid==null && !input.clearJob && saved.hasNonNull("jobId")){
            long last=saved.get("jobId").asLong();
            if(jobs.job(uid(),false,last)!=null) jid=last;
        }
        var q=new Ask(input.message,input.requestKey,rid,vid,jid,input.goal,input.confirmedExport,false,false);
        var context=snapshot(chat,q);
        var policy=policies.current();
        context.put("policy",policy.policy());
        // 旧会话只在首次升级时读取最近的问题，主动清除后的 {} 永不回填。
        if(saved.remove("legacy")!=null) {
            var history=b.db.queryForList("""
                SELECT question FROM agent_runs WHERE conversation_id=? AND user_id=? AND question IS NOT NULL ORDER BY id DESC LIMIT 6
                """,String.class,chat,uid());
            Collections.reverse(history);
            history.add(input.message);
            context.put("messages",history);
        }
        if(saved.hasNonNull("checkpoint")) {
            var cp=saved.get("checkpoint");
            require((uid()+":"+chat).equals(cp.path("thread_id").asText()));
            var last=b.db.queryForList("SELECT status FROM agent_runs WHERE user_id=? AND conversation_id=? ORDER BY id DESC LIMIT 1",String.class,uid(),chat);
            if(!last.isEmpty() && cp.path("memory") instanceof com.fasterxml.jackson.databind.node.ObjectNode state) state.put("status",last.get(0));
            context.put("checkpoint",cp);
        }
        saved.remove(List.of("resumeId","versionId","jobId"));
        if(rid!=null) saved.put("resumeId",rid.toString()).put("versionId",vid.toString());
        if(jid!=null) saved.put("jobId",jid.toString());
        if(b.db.queryForObject("SELECT COUNT(*) FROM agent_runs WHERE user_id=? AND status='RUNNING'",Integer.class,uid())>=2)
            throw new Problem(429,"LIMIT","同时最多运行两个任务");
        long run=b.insert("""
            INSERT INTO agent_runs(user_id,conversation_id,version_id,job_id,request_key,request_hash,trace_id,task_type,status,input_snapshot)
            VALUES(?,?,?,?,?,?,?,'CHAT','RUNNING',?)
            """,uid(),chat,q.versionId,q.jobId,q.requestKey.toString(),digest,MDC.get("traceId"),
            b.encode(Map.of("goal",Objects.toString(q.goal,"auto"),"confirmed",q.confirmedExport,"modelRevision",policy.revision(),"promptIds",policy.prompts())));
        message(chat,run,"USER",q.message);
        b.db.update("UPDATE conversations SET summary=?,updated_at=NOW(3),title=IF(title='新对话',LEFT(?,32),title) WHERE id=? AND user_id=?",b.encode(saved),q.message,chat,uid());
        return new Started(run,context,policy);
    }
    private void message(long chat,long run,String sender,String body) {
        String column=sender.equals("USER")?"question":"answer";
        if(b.db.update("UPDATE agent_runs SET "+column+"=? WHERE id=? AND user_id=? AND conversation_id=?",body,run,uid(),chat)!=1)
            throw missing();
    }

    @PostMapping("/conversations/{id}/stream")
    public void run(@PathVariable long id,@Valid @RequestBody Ask input,HttpServletResponse response)
            throws IOException,java.security.NoSuchAlgorithmException {
        String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(b.encode(input).getBytes(StandardCharsets.UTF_8)));
        var started=Objects.requireNonNull(tx.execute(t->begin(id,input,hash)));
        long run=started.run();
        var context=started.context();
        response.setContentType("text/event-stream;charset=UTF-8");
        response.setHeader("X-Accel-Buffering","no");
        var answer=new StringBuilder();
        var pdf=new StringBuilder();
        var progress=com.fasterxml.jackson.databind.node.JsonNodeFactory.instance.objectNode();
        var out=response.getOutputStream();
        try {
            var personal=Boolean.TRUE.equals(context.get("external")) && Boolean.TRUE.equals(started.policy().policy().get("enabled"))
                    && input.goal==null ? models.current() : null;
            ai.forward(run,context,out,personal,(event,data)->{
                if(event.equals("usage")){
                    policies.record(run,started.policy(),data);
                    return;
                }
                if(event.equals("checkpoint")){
                    var cp=data.path("checkpoint");
                    memory.checkpoint(id,run,cp);
                    var task=cp.path("memory");
                    progress.put("summarized",!task.path("summary").asText().isBlank());
                    progress.put("step",task.path("step").asInt());
                    return;
                }
                if(event.equals("artifact")){
                    require(input.confirmedExport && pdf.length()<2000000);
                    pdf.append(data.path("chunk").asText());
                    return;
                }
                if(event.equals("text_delta")) {
                    require(answer.length()<16000);
                    answer.append(data.path("delta").asText());
                    return;
                }
                String summary=data.path("summary").asText();
                b.db.update("""
                    UPDATE agent_runs SET events=JSON_ARRAY_APPEND(events,'$',JSON_OBJECT(
                        'seq',?,'event',?,'tool',?,'status',?,'summary',?,'durationMs',?))
                    WHERE id=? AND user_id=? AND status='RUNNING'
                    """,data.path("seq").asInt(),event,data.path("tool").asText(null),data.path("status").asText(),
                        event.equals("tool_completed")?"":summary,data.path("durationMs").asInt(),run,uid());
                if(event.equals("task_completed") || event.equals("error")) {
                    String status=data.path("status").asText();
                    require(Set.of("WAITING_INPUT","SUCCEEDED","FAILED","CANCELLED").contains(status));
                    boolean exported=!pdf.isEmpty() && status.equals("SUCCEEDED");
                    tx.executeWithoutResult(t->{
                        if(b.db.update("""
                            UPDATE agent_runs SET status=?,result_json=?,finished_at=NOW(3) WHERE user_id=? AND id=? AND status='RUNNING'
                            """,status,exported?b.encode(Map.of("pdf",pdf.toString())):null,uid(),run)!=1) throw stale();
                        message(id,run,"ASSISTANT",event.equals("error")?summary:answer.toString());
                    });
                    data.setAll(progress);
                    if(exported) data.put("resultRef",Long.toString(run));
                }
            });
        } catch(RuntimeException ex) {
            tx.executeWithoutResult(t->{
                if (b.db.update("UPDATE agent_runs SET status='FAILED',finished_at=NOW(3),error_code='AI_UNAVAILABLE' WHERE id=? AND user_id=? AND status='RUNNING'",run,uid())==1)
                    message(id,run,"ASSISTANT","助手服务中断，请稍后重试");
            });
            String failure=b.encode(ApiResponse.of("AI_UNAVAILABLE","助手服务中断",Map.of("runId",Long.toString(run),"status","FAILED","summary","助手服务中断，请稍后重试")));
            out.write(("event: error\ndata: "+failure+"\n\n").getBytes(StandardCharsets.UTF_8));
        }
    }
    @GetMapping("/runs/by-key/{key}") @Transactional(readOnly=true)
    public ApiResponse<?> byKey(@PathVariable UUID key,@RequestHeader(name="Last-Event-ID",defaultValue="0") long cursor) {
        var row=b.one("SELECT id FROM agent_runs WHERE user_id=? AND request_key=? AND task_type='CHAT'",uid(),key.toString());
        return progress(((Number)row.get("id")).longValue(),cursor);
    }

    /** 有界增量回放，仅重读已持久化的安全事件和最终消息，不重新调用模型。 */
    @GetMapping("/runs/{id}") @Transactional(readOnly=true)
    public ApiResponse<?> progress(@PathVariable long id,@RequestHeader(name="Last-Event-ID",defaultValue="0") long cursor) {
        require(cursor>=0 && id>0);
        var row=b.one("""
            SELECT CAST(a.id AS CHAR) runId,CAST(a.conversation_id AS CHAR) conversationId,a.status,
              a.answer text,IF(a.status='SUCCEEDED' AND r.status!='ARCHIVED'
              AND a.finished_at > UTC_TIMESTAMP(3) - INTERVAL 24 HOUR
                     AND JSON_CONTAINS_PATH(a.result_json,'one','$.pdf'),CAST(a.id AS CHAR),NULL) resultRef
            FROM agent_runs a
            LEFT JOIN resume_versions v ON a.version_id=v.id AND v.user_id=a.user_id
            LEFT JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
            WHERE a.id=? AND a.user_id=? AND a.task_type='CHAT' AND a.conversation_id IS NOT NULL
            """,id,uid());
        row.put("events",b.db.queryForList("""
            SELECT s.seq,s.event,s.tool,s.summary,s.status
            FROM agent_runs a JOIN JSON_TABLE(a.events,'$[*]' COLUMNS(
                seq INT PATH '$.seq',event VARCHAR(32) PATH '$.event',tool VARCHAR(64) PATH '$.tool',
                summary TEXT PATH '$.summary',status VARCHAR(32) PATH '$.status')) s ON TRUE
            WHERE a.user_id=? AND a.id=? AND s.seq>?
            ORDER BY s.seq LIMIT 64
            """,uid(),id,cursor));
        return ok(row);
    }

    @PostMapping("/runs/{id}/cancel")
    public ApiResponse<?> cancel(@PathVariable long id){
        b.one("SELECT id FROM agent_runs WHERE id=? AND user_id=? AND status='RUNNING' AND task_type='CHAT'",id,uid());
        ai.cancel(id);
        return ok(null);
    }
    @GetMapping("/runs/{id}/pdf")
    public ResponseEntity<byte[]> download(@PathVariable long id) {
        var row=b.one("""
            SELECT result_json->>'$.pdf' pdf FROM agent_runs a JOIN resume_versions v ON a.version_id=v.id AND a.user_id=v.user_id
            JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
            WHERE a.user_id=? AND a.id=? AND a.status='SUCCEEDED' AND r.status!='ARCHIVED'
              AND a.task_type='CHAT' AND a.finished_at > UTC_TIMESTAMP(3) - INTERVAL 24 HOUR
              AND a.result_json->>'$.pdf' IS NOT NULL
            """,uid(),id);
        return ResponseEntity.ok().header("Cache-Control","no-store").header("Content-Disposition","attachment; filename=resume.pdf")
                .contentType(org.springframework.http.MediaType.APPLICATION_PDF).body(Base64.getDecoder().decode(row.get("pdf").toString()));
    }
}
