package cn.smartresume.jobs;

import cn.smartresume.common.*;
import cn.smartresume.resume.ResumeMapper;
import cn.smartresume.system.AiClient;
import jakarta.validation.Valid;
import jakarta.validation.constraints.Positive;
import java.nio.charset.StandardCharsets;
import java.security.*;
import java.util.*;
import org.slf4j.MDC;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;

import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.Problem.*;

@RestController
@RequestMapping("/api/v1/matches")
public class MatchController {
    private final Business b;
    private final AiClient ai;
    private final ResumeMapper resumes;
    private final CatalogMapper jobs;
    private final TransactionTemplate tx;

    public MatchController(Business b,AiClient ai,ResumeMapper resumes,CatalogMapper jobs,TransactionTemplate tx) {
        this.b=b;this.ai=ai;this.resumes=resumes;this.jobs=jobs;this.tx=tx;
    }

    record Input(@Positive long resumeId,@Positive long versionId,@Positive long jobId,@Positive int revision) {}

    @PostMapping
    public ApiResponse<?> match(@RequestBody @Valid Input input) throws NoSuchAlgorithmException {
        var version=resumes.version(uid(),input.resumeId,input.versionId);
        var row=jobs.job(uid(),false,input.jobId);
        if(version==null || row==null) throw missing();
        if(((Number)row.get("revision")).intValue()!=input.revision) throw stale();
        var job=MatchContext.job(b,row);
        var policy=MatchContext.policy(b);
        var args=new HashMap<>(MatchContext.inputs(b,policy));
        args.put("job",job);
        args.put("resume",b.decode(version.get("content")));
        // 外部计算完成后才开始持久化事务，不接受客户端传入任何分数。
        var result=ai.match(args);
        var score=result.path("total_score");
        if(score.isNull()) throw new Problem(422,"INSUFFICIENT_REQUIREMENTS","岗位没有明确的计分要求，请补充技能、职责或其他条件");
        if(!score.isNumber() || score.asDouble()<0 || score.asDouble()>100 ||
                !Long.toString(input.jobId).equals(result.path("job").asText()) ||
                !result.path("dimension_scores").isObject()) throw new Problem(502,"INVALID_SCORE","匹配结果无效");
        var snapshot=new HashMap<>(row);
        snapshot.putAll(job);
        snapshot.remove("favorite");
        var hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(b.encode(input).getBytes(StandardCharsets.UTF_8)));
        long id=Objects.requireNonNull(tx.execute(t->{
            var resume=b.one("SELECT title FROM resumes WHERE user_id=? AND id=? AND status!='ARCHIVED' FOR SHARE",uid(),input.resumeId);
            b.one("""
                SELECT id FROM jobs WHERE id=? AND revision=? AND status='PUBLISHED'
                AND (visibility='PUBLIC' OR owner_id=?) FOR SHARE
                """,input.jobId,input.revision,uid());
            var saved=Map.of("versionId",String.valueOf(input.versionId),"resumeTitle",resume.get("title"),
                "versionNo",version.get("no"),"policyVersion",policy.get("version"),"inputs",MatchContextSnapshot.of(args));
            long run=b.insert("""
                INSERT INTO agent_runs(user_id,version_id,job_id,request_key,request_hash,trace_id,task_type,status,input_snapshot,finished_at)
                VALUES(?,?,?,?,?,?,'MATCH','SUCCEEDED',?,UTC_TIMESTAMP(3))
                """,uid(),input.versionId,input.jobId,UUID.randomUUID().toString(),hash,MDC.get("traceId"),b.encode(saved));
            return b.insert("""
                INSERT INTO analysis_reports(user_id,run_id,report_type,policy_id,job_snapshot,total_score,details)
                VALUES(?,?,'MATCH',?,?,?,?)
                """,uid(),run,policy.get("id"),b.encode(snapshot),score.decimalValue(),b.encode(result));
        }));
        return ok(Map.of("id",Long.toString(id),"result",result));
    }

    // 仅保存复算所需的策略和词典，简历通过不可变版本关联。
    private static class MatchContextSnapshot {
        static Map<String,Object> of(Map<String,Object> args) {
            return Map.of("dictionary",args.get("dictionary"),"weights",args.get("weights"),"as_of",args.get("as_of"));
        }
    }

    @GetMapping
    public ApiResponse<?> list(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size) {
        require(page>=1 && page<=100000 && size>0 && size<=100);
        String from="""
             FROM analysis_reports p JOIN agent_runs a ON a.id=p.run_id AND a.user_id=p.user_id
             JOIN resume_versions v ON v.id=a.version_id AND v.user_id=p.user_id
             JOIN resumes r ON r.id=v.resume_id AND r.user_id=p.user_id
             WHERE p.user_id=? AND p.report_type='MATCH' AND r.status!='ARCHIVED'
            """;
        var items=b.db.queryForList("""
            SELECT CAST(p.id AS CHAR) id,CAST(v.resume_id AS CHAR) resumeId,CAST(a.version_id AS CHAR) versionId,
              a.input_snapshot->>'$.resumeTitle' resumeTitle,v.version_no versionNo,p.details,p.job_snapshot job,
              DATE_FORMAT(p.created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt
            """+from+" ORDER BY p.id DESC LIMIT ? OFFSET ?",uid(),size,(page-1)*size);
        for(var row:items) for(String key:List.of("job","details")) row.put(key,b.decode(row.get(key)));
        return ok(Map.of("items",items,"total",b.db.queryForObject("SELECT COUNT(*) "+from,Long.class,uid()),"page",page,"size",size));
    }

    @DeleteMapping("/{id}") @Transactional
    public ApiResponse<?> remove(@PathVariable long id) {
        var row=b.one("SELECT run_id FROM analysis_reports WHERE id=? AND user_id=? AND report_type='MATCH' FOR UPDATE",id,uid());
        b.db.update("DELETE FROM analysis_reports WHERE id=? AND user_id=?",id,uid());
        b.db.update("DELETE FROM agent_runs WHERE id=? AND user_id=? AND conversation_id IS NULL AND task_type='MATCH'",row.get("run_id"),uid());
        return ok(null);
    }
}
