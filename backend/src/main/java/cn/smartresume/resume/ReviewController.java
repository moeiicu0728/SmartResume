package cn.smartresume.resume;

import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import cn.smartresume.jobs.CatalogMapper;
import cn.smartresume.jobs.MatchContext;
import cn.smartresume.system.AiClient;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.*;
import org.slf4j.MDC;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.transaction.support.TransactionTemplate;
import org.springframework.web.bind.annotation.*;

import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;

/** 业务端只传授权快照。耗时计算不占用数据库事务。 */
@RestController
@RequestMapping("/api/v1")
public class ReviewController {
    private final Business b;
    private final ResumeMapper resumes;
    private final CatalogMapper jobs;
    private final AiClient ai;
    private final TransactionTemplate tx;

    public ReviewController(Business b, ResumeMapper resumes, CatalogMapper jobs, AiClient ai, TransactionTemplate tx) {
        this.b=b; this.resumes=resumes; this.jobs=jobs; this.ai=ai; this.tx=tx;
    }

    record Review(@Positive long resumeId, @Positive long versionId,
                  @NotNull @Pattern(regexp="DIAGNOSIS|POLISH") String type, @Positive Long jobId,
                  @Positive Integer revision, @Pattern(regexp="专业简洁|自然表达|突出成果") String style,
                  @Pattern(regexp="全部内容|个人简介|工作与实习|项目经历|专业技能") String scope) {}
    record Rank(@Positive long resumeId, @Positive long versionId,
                @NotEmpty @Size(max=50) List<@Positive @NotNull Long> jobIds) {}
    record Export(@Positive long versionId, @AssertTrue boolean confirmed) {}

    private Map<String,Object> version(long id,long vid) {
        var v=resumes.version(uid(),id,vid);
        if(v==null) throw missing();
        return v;
    }
    private HashMap<String,Object> inputs(Map<String,Object> version) {
        var args=new HashMap<>(MatchContext.inputs(b,MatchContext.policy(b)));
        var content=(JsonNode)b.decode(version.get("content"));
        if(content.at("/basics/name").asText().isBlank() || content.at("/basics/role").asText().isBlank())
            throw new Problem(422,"EMPTY_RESUME","请先核对并保存简历正文");
        args.put("resume",content);
        return args;
    }

    @PostMapping("/resumes/{id}/parse")
    public Object parse(@PathVariable long id) {
        var file=b.one("""
            SELECT f.format,p.payload FROM resume_files f JOIN private_files p
            ON p.storage_key=f.storage_key AND p.user_id=f.user_id
            JOIN resumes r ON r.id=f.resume_id AND r.user_id=f.user_id
            WHERE f.resume_id=? AND f.user_id=? AND f.kind='SOURCE' AND r.status!='ARCHIVED'
            """,id,uid());
        return ok(ai.resume("parse",Map.of("format",file.get("format"),"file",file.get("payload"))));
    }

    @PostMapping("/resumes/{id}/pdf")
    public ResponseEntity<byte[]> pdf(@PathVariable long id,@Valid @RequestBody Export input) {
        var v=version(id,input.versionId);
        var content=(JsonNode)b.decode(v.get("content"));
        require(!content.at("/basics/name").asText().isBlank());
        var result=ai.resume("export",Map.of("resume",content,"template",v.get("templateId")));
        byte[] pdf=Base64.getDecoder().decode(result.path("pdf").asText());
        if(pdf.length<5 || !new String(pdf,0,5,StandardCharsets.US_ASCII).equals("%PDF-"))
            throw new Problem(502,"EXPORT_FAILED","生成的文档无效");
        version(id,input.versionId);
        return ResponseEntity.ok().contentType(MediaType.APPLICATION_PDF)
            .header("Content-Disposition","attachment; filename=resume-v"+v.get("no")+".pdf").body(pdf);
    }

    @PostMapping("/recommendations")
    public Object rank(@Valid @RequestBody Rank input) {
        var args=inputs(version(input.resumeId,input.versionId));
        var ids=new LinkedHashSet<>(input.jobIds);
        require(ids.size()==input.jobIds.size());
        args.put("jobs",ids.stream().map(id->{
            var job=jobs.job(uid(),false,id);
            if(job==null || !"PUBLIC".equals(job.get("visibility"))) throw missing();
            return MatchContext.job(b,job);
        }).toList());
        return ok(ai.resume("rank",args));
    }

    @PostMapping("/reviews")
    public Object review(@Valid @RequestBody Review input) throws NoSuchAlgorithmException {
        require((input.jobId==null)==(input.revision==null));
        boolean polish=input.type.equals("POLISH");
        require(polish || (input.jobId==null && input.style==null && input.scope==null));
        var v=version(input.resumeId,input.versionId);
        var args=inputs(v);
        args.put("type",input.type);
        if (polish) {
            args.put("style",Objects.requireNonNullElse(input.style,"专业简洁"));
            args.put("scope",Objects.requireNonNullElse(input.scope,"全部内容"));
        }
        args.put("knowledge",b.db.queryForList("""
            SELECT index_key FROM knowledge_documents WHERE index_status='READY' AND index_key IS NOT NULL
            """,String.class));
        if(input.jobId!=null) {
            var job=jobs.job(uid(),false,input.jobId);
            if(job==null) throw missing();
            if(((Number)job.get("revision")).intValue()!=input.revision) throw stale();
            args.put("job",MatchContext.job(b,job));
        }
        var result=ai.resume("review",args);
        if(!(result instanceof ObjectNode data) || !input.type.equals(result.path("type").asText()) ||
            (polish ? (!result.path("verified").asBoolean() || !result.path("changes").isArray()) :
            !result.path("issues").isArray())) throw new Problem(502,"INVALID_REVIEW","未取得已核验的分析结果");
        var digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256")
                .digest(b.encode(input).getBytes(StandardCharsets.UTF_8)));
        return tx.execute(t->{
            var row=b.one("SELECT title FROM resumes WHERE user_id=? AND id=? AND status!='ARCHIVED' FOR SHARE",uid(),input.resumeId);
            if(input.jobId!=null) {
                var job=b.one("""
                    SELECT CAST(id AS CHAR) id,title,COALESCE(company,'') company,revision FROM jobs
                    WHERE id=? AND revision=? AND status='PUBLISHED' AND (visibility='PUBLIC' OR owner_id=?) FOR SHARE
                    """,input.jobId,input.revision,uid());
                data.set("job",(JsonNode)b.decode(b.encode(job)));
            }
            var snapshot=Map.of("resumeTitle",row.get("title"),"versionNo",v.get("no"),"input",input);
            long id=b.insert("""
                INSERT INTO agent_runs(user_id,version_id,job_id,request_key,request_hash,trace_id,task_type,
                    status,input_snapshot,result_json,finished_at)
                VALUES(?,?,?,?,?,?,?,'SUCCEEDED',?,?,UTC_TIMESTAMP(3))
                """,uid(),input.versionId,input.jobId,UUID.randomUUID().toString(),digest,MDC.get("traceId"),
                input.type,b.encode(snapshot),b.encode(data));
            return ok(Map.of("id",Long.toString(id)));
        });
    }

    @GetMapping("/reviews")
    public Object list(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size) {
        require(page>=1 && page<=100000 && size>=1 && size<=100);
        String from="""
             FROM agent_runs a JOIN resume_versions v ON v.id=a.version_id AND v.user_id=a.user_id
             JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
             WHERE a.user_id=? AND a.conversation_id IS NULL AND a.task_type IN ('DIAGNOSIS','POLISH')
               AND a.status='SUCCEEDED' AND r.status!='ARCHIVED'
            """;
        var rows=b.db.queryForList("""
            SELECT CAST(a.id AS CHAR) id,CAST(v.resume_id AS CHAR) resumeId,CAST(a.version_id AS CHAR) versionId,
              a.input_snapshot->>'$.resumeTitle' resumeTitle,v.version_no versionNo,a.result_json details,
              DATE_FORMAT(a.created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt
            """+from+" ORDER BY a.id DESC LIMIT ? OFFSET ?",uid(),size,(page-1)*size);
        for(var row:rows) row.put("details",b.decode(row.get("details")));
        return ok(Map.of("items",rows,"page",page,"size",size,"total",b.db.queryForObject("SELECT COUNT(*) "+from,Long.class,uid())));
    }

    @DeleteMapping("/reviews/{id}")
    @Transactional
    public Object delete(@PathVariable long id) {
        if(b.db.update("""
            DELETE FROM agent_runs WHERE id=? AND user_id=? AND conversation_id IS NULL
                AND task_type IN ('DIAGNOSIS','POLISH') AND status='SUCCEEDED'
            """,id,uid())!=1) throw missing();
        return ok(null);
    }
}
