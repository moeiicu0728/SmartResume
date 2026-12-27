package cn.smartresume.resume;

import cn.smartresume.common.*;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.node.ObjectNode;
import static cn.smartresume.common.Business.uid;
import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;
import static cn.smartresume.common.Pages.*;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.util.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;
import java.security.*;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.http.*;

@RestController
@RequestMapping("/api/v1")
public class ResumeController {
    private final ResumeMapper mapper;
    private final Business b;
    private final Uploads files;
    public ResumeController(ResumeMapper mapper,Business b,Uploads files) {
        this.mapper=mapper; this.b=b; this.files=files;
    }

    record Create(@NotBlank @Size(max=128) String title,@Size(max=64) String templateId) {}
    record Edit(@Positive int baseRevision,@NotBlank @Size(max=128) String title,@Size(max=64) String templateId) {}
    record Save(@Positive int baseRevision,@Size(max=128) String title,@Size(max=64) String templateId,
                @NotNull @Valid Content content) {}
    record Restore(@Positive int baseRevision,@Positive long versionId) {}

    @GetMapping("/templates")
    public ApiResponse<?> templates() {
        return ok(b.db.queryForList("""
            SELECT code id,name,layout->>'$.color' color,layout->>'$.description' description
            FROM resume_templates WHERE enabled=1 ORDER BY id
            """));
    }
    private String defaultTemplate() {
        return b.one("SELECT code FROM resume_templates WHERE enabled=1 ORDER BY id LIMIT 1").get("code").toString();
    }
    private long template(String code) {
        return b.db.queryForList("SELECT id FROM resume_templates WHERE code=? AND enabled=1 ORDER BY version DESC LIMIT 1",
                Long.class,code).stream().findFirst().orElseThrow(Problem::invalid);
    }
    private Map<String,Object> owned(long id) {
        var r=mapper.get(uid(),id);
        if (r==null) throw missing();
        return r;
    }
    private Map<String,Object> decode(Map<String,Object> v) {
        if (v==null) throw missing();
        v.put("content",b.decode(v.get("content")));
        return v;
    }
    private void snapshot(long id,int no,String code,String origin,String json) {
        b.db.update("""
            INSERT INTO resume_versions(user_id,resume_id,version_no,source,content,template_code,origin)
            VALUES(?,?,?,?,?,?,?)
            """,uid(),id,no,Set.of("RESTORE","POLISH").contains(origin) ? origin : "EDIT",json,code,origin);
    }
    private long create(String title,String code,String origin,String json) {
        require(title!=null && !title.isBlank() && title.length()<=128);
        if (code==null) code=defaultTemplate();
        long id=b.insert("INSERT INTO resumes(user_id,title,template_id,revision,status) VALUES(?,?,?,1,?)",
                uid(),title.strip(),template(code),origin.equals("COPY") ? "READY" : "DRAFT");
        snapshot(id,1,code,origin,json);
        return id;
    }
    @PostMapping("/resumes") @Transactional
    public ApiResponse<?> create(@Valid @RequestBody Create c) {
        return detail(create(c.title,c.templateId,"CREATE",b.encode(Content.blank())));
    }
    @PostMapping("/resumes/upload") @Transactional
    public ApiResponse<?> upload(@RequestParam MultipartFile file,@RequestParam(required=false) String title,
                                 @RequestParam(required=false) String templateId) throws NoSuchAlgorithmException {
        var src=files.source(file);
        long id=create(title==null ? "上传简历" : title,templateId,"UPLOAD",b.encode(Content.blank()));
        String digest=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(src.bytes()));
        b.db.update("""
            INSERT INTO resume_files(user_id,resume_id,kind,format,storage_key,size_bytes,sha256)
            VALUES(?,?,'SOURCE',?,?,?,?)
            """,uid(),id,src.format(),files.store(src.bytes()),src.bytes().length,digest);
        return detail(id);
    }
    @GetMapping("/resumes/{id}/file")
    public ResponseEntity<byte[]> download(@PathVariable long id) {
        var file=b.one("""
            SELECT f.format,p.payload FROM resume_files f JOIN private_files p ON p.storage_key=f.storage_key AND p.user_id=f.user_id
             JOIN resumes r ON r.id=f.resume_id AND r.user_id=f.user_id
            WHERE f.user_id=? AND f.resume_id=? AND f.kind='SOURCE' AND r.status!='ARCHIVED'
            """,uid(),id);
        boolean pdf="PDF".equals(file.get("format"));
        return ResponseEntity.ok().contentType(pdf ? MediaType.APPLICATION_PDF :
                MediaType.valueOf("application/vnd.openxmlformats-officedocument.wordprocessingml.document"))
                .header("Content-Disposition","attachment; filename=resume."+(pdf?"pdf":"docx"))
                .body((byte[])file.get("payload"));
    }
    @GetMapping("/resumes") @Transactional(readOnly=true)
    public ApiResponse<?> list(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size) {
        return result(mapper.list(page(page,size),uid()));
    }
    @GetMapping("/resumes/{id}") @Transactional(readOnly=true)
    public ApiResponse<?> detail(@PathVariable long id) {
        var r=owned(id);
        r.put("current",decode(mapper.current(uid(),id)));
        return ok(r);
    }
    @GetMapping("/resumes/{id}/versions") @Transactional(readOnly=true)
    public ApiResponse<?> versions(@PathVariable long id,@RequestParam(defaultValue="1") int page,
                                   @RequestParam(defaultValue="20") int size) {
        owned(id);
        var data=mapper.versions(page(page,size),uid(),id);
        data.getRecords().forEach(this::decode);
        return result(data);
    }
    @GetMapping("/resumes/{id}/versions/{vid}")
    public ApiResponse<?> version(@PathVariable long id,@PathVariable long vid) {
        return ok(decode(mapper.version(uid(),id,vid)));
    }
    private ApiResponse<?> append(long id,int base,String title,String code,String origin,String json) {
        var r=owned(id);
        if (title==null) title=r.get("title").toString();
        require(!title.isBlank());
        if (code==null) code=r.get("templateId").toString();
        // 停用只影响新选择。同一简历继续编辑或恢复历史版本时仍能访问原布局。
        Long templateId=null;
        if(!code.equals(r.get("templateId"))) {
            if(origin.equals("RESTORE")) templateId=b.db.queryForObject(
                "SELECT MAX(id) FROM resume_templates WHERE code=?",Long.class,code);
            if(templateId==null) templateId=template(code);
        }
        if (b.db.update("""
            UPDATE resumes SET revision=revision+1,title=?,template_id=COALESCE(?,template_id),status=?
            WHERE id=? AND user_id=? AND revision=? AND status!='ARCHIVED'
            """,title.strip(),templateId,origin.equals("META") ? r.get("status") : "READY",id,uid(),base)!=1) throw stale();
        snapshot(id,base+1,code,origin,json);
        return detail(id);
    }
    @PatchMapping("/resumes/{id}") @Transactional
    public ApiResponse<?> edit(@PathVariable long id,@Valid @RequestBody Edit edit) {
        var current=decode(mapper.current(uid(),id));
        return append(id,edit.baseRevision,edit.title,edit.templateId,"META",b.encode(current.get("content")));
    }
    @PostMapping("/resumes/{id}/versions") @Transactional
    public ApiResponse<?> save(@PathVariable long id,@Valid @RequestBody Save input) {
        input.content.check();
        return append(id,input.baseRevision,input.title,input.templateId,"EDIT",b.encode(input.content));
    }
    record Accept(@Positive long reviewId, @Positive int baseRevision,
                  @NotEmpty @Size(max=102) List<@NotBlank @Size(max=120) String> accepted) {}

    /** 浏览器只提交选中的段落 ID。候选、原文和版本均取自本人已审核的记录。 */
    @PostMapping("/resumes/{id}/apply") @Transactional
    public ApiResponse<?> apply(@PathVariable long id,@Valid @RequestBody Accept input) {
        var row=b.one("""
            SELECT a.result_json,v.content,v.version_no FROM agent_runs a JOIN resume_versions v
                ON v.id=a.version_id AND v.user_id=a.user_id
            WHERE a.id=? AND a.user_id=? AND v.resume_id=? AND a.task_type='POLISH'
                AND a.status='SUCCEEDED' AND a.conversation_id IS NULL FOR SHARE
            """,input.reviewId,uid(),id);
        if(((Number)row.get("version_no")).intValue()!=input.baseRevision) throw stale();
        var report=(JsonNode)b.decode(row.get("result_json"));
        var content=(ObjectNode)b.decode(row.get("content"));
        var requested=new HashSet<>(input.accepted);
        require(requested.size()==input.accepted.size() && report.path("verified").asBoolean());
        for(var change:report.path("changes")) {
            String key=change.path("id").asText();
            if(!requested.remove(key)) continue;
            require(change.path("verified").asBoolean());
            if(key.equals("skills")) {
                var ordered=change.path("values");
                require(ordered.isArray() && sortedSkills(ordered).equals(sortedSkills(content.path("skills"))));
                content.set("skills",ordered);
                continue;
            }
            ObjectNode target=null;
            String field="description";
            if(key.equals("summary")) {
                field="summary";
                target=(ObjectNode)content.get("basics");
            } else {
                for(String group:List.of("projects","experiences")) {
                    for(var e:content.path(group)) if(key.equals(group+"/"+e.path("id").asText())) target=(ObjectNode)e;
                }
            }
            String next=change.path("after").asText("");
            require(target!=null && target.path(field).asText().equals(change.path("before").asText())
                    && !next.isBlank() && next.length()<=(field.equals("summary")?5000:10000));
            target.put(field,next);
        }
        require(requested.isEmpty());
        return append(id,input.baseRevision,null,null,"POLISH",b.encode(content));
    }

    private List<String> sortedSkills(JsonNode values) {
        List<String> skills=new ArrayList<>();
        for(var value:values) {
            require(value.isTextual());
            skills.add(value.textValue());
        }
        return skills.stream().sorted().toList();
    }
    @PostMapping("/resumes/{id}/restore") @Transactional
    public ApiResponse<?> restore(@PathVariable long id,@Valid @RequestBody Restore input) {
        var version=decode(mapper.version(uid(),id,input.versionId));
        return append(id,input.baseRevision,null,version.get("templateId").toString(),"RESTORE",b.encode(version.get("content")));
    }
    @PostMapping("/resumes/{id}/copy") @Transactional
    public ApiResponse<?> copy(@PathVariable long id) {
        var r=owned(id);
        String title=r.get("title").toString();
        var code=r.get("templateId").toString();
        if(b.db.queryForObject("SELECT COUNT(*) FROM resume_templates WHERE enabled=1 AND code=?",Integer.class,code)==0)
            code=defaultTemplate();
        return detail(create(title.substring(0,Math.min(120,title.length()))+" 副本",code,
                "COPY",b.encode(decode(mapper.current(uid(),id)).get("content"))));
    }
    @PutMapping("/resumes/{id}/primary") @Transactional
    public ApiResponse<?> primary(@PathVariable long id) {
        b.one("SELECT id FROM resumes WHERE id=? AND user_id=? AND status!='ARCHIVED' FOR UPDATE",id,uid());
        b.db.update("INSERT INTO primary_resumes VALUES(?,?) ON DUPLICATE KEY UPDATE resume_id=?",uid(),id,id);
        return ok(null);
    }
    @DeleteMapping("/resumes/{id}") @Transactional
    public ApiResponse<?> archive(@PathVariable long id,@RequestParam int baseRevision) {
        owned(id);
        if (b.db.update("UPDATE resumes SET status='ARCHIVED' WHERE user_id=? AND id=? AND revision=? AND status!='ARCHIVED'",
                uid(),id,baseRevision)!=1) throw stale();
        b.db.update("DELETE FROM primary_resumes WHERE resume_id=? AND user_id=?",id,uid());
        b.db.update("""
            DELETE p FROM private_files p JOIN resume_files f ON f.storage_key=p.storage_key AND p.user_id=f.user_id
             WHERE f.user_id=? AND f.resume_id=?
            """,uid(),id);
        b.db.update("DELETE FROM resume_files WHERE user_id=? AND resume_id=?",uid(),id);
        return ok(null);
    }
}
