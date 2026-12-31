package cn.smartresume.jobs;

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

@RestController
@RequestMapping("/api/v1")
public class JobController {
    private final CatalogMapper mapper;
    private final Business b;
    public JobController(CatalogMapper mapper,Business b) { this.mapper=mapper; this.b=b; }
    public enum Status { DRAFT,PUBLISHED,ARCHIVED }
    enum Scope { ALL,PUBLIC,PRIVATE,FAVORITE }
    public record Job(@NotBlank @Size(max=128) String title,@NotBlank @Size(max=20000) String description,
          @Size(max=128) String company,@Size(max=64) String city,@Size(max=48) String salary,
          @Size(max=64) String industry,@Size(max=48) String scale,@Size(max=32) String degree,
          @Min(0) @Max(1200) Integer experienceMonths,@Size(max=50) List<@NotBlank @Size(max=64) String> majors,
          @Size(max=50) List<@NotBlank @Size(max=80) String> skills,@Size(max=50) List<@NotBlank @Size(max=80) String> bonus,Status status,@Positive Integer revision) {}
    record Publish(@NotNull Status status,@Positive int revision) {}

    private void enrich(Map<String,Object> row) {
        if (row==null) throw missing();
        for (String key:List.of("skills","bonus","majors"))
            row.put(key,row.get(key)==null ? List.of() : b.decode(row.get(key)));
    }
    private ApiResponse<?> detail(long id,boolean admin) {
        var r=mapper.job(uid(),admin,id);
        enrich(r);
        return ok(r);
    }
    private ApiResponse<?> list(int page,int size,boolean admin,Scope scope,String city,String status,long skillId,String keyword) {
        require(city.length()<=64 && keyword.length()<=128 && skillId>=0);
        var rows=mapper.jobs(page(page,size),uid(),admin,scope.name(),city,status,skillId,keyword.strip());
        rows.getRecords().forEach(this::enrich);
        return result(rows);
    }
    @GetMapping("/jobs")
    public ApiResponse<?> jobs(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size,
            @RequestParam(defaultValue="ALL") Scope scope,@RequestParam(defaultValue="") String city,
            @RequestParam(defaultValue="0") long skillId,@RequestParam(defaultValue="") String keyword) {
        return list(page,size,false,scope,city,"",skillId,keyword);
    }
    @GetMapping("/admin/jobs")
    public ApiResponse<?> adminJobs(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size,
            @RequestParam(required=false) Status status,@RequestParam(defaultValue="") String keyword) {
        return list(page,size,true,Scope.ALL,"",Objects.toString(status,""),0,keyword);
    }
    @GetMapping("/jobs/{id}")
    public ApiResponse<?> detail(@PathVariable long id) { return detail(id,false); }
    @GetMapping("/admin/jobs/{id}")
    public ApiResponse<?> adminDetail(@PathVariable long id) { return detail(id,true); }

    private ApiResponse<?> write(Long id,boolean admin,Job j) {
        String visibility=admin?"PUBLIC":"PRIVATE";
        String status=admin?Objects.toString(j.status,"DRAFT"):"PUBLISHED";
        if (id==null) {
            id=b.insert("""
                INSERT INTO jobs(owner_id,visibility,title,description,company,city,salary,industry,scale,education,
                  experience_months,majors,status) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,admin?null:uid(),visibility,j.title,j.description,j.company,j.city,j.salary,j.industry,j.scale,
                    j.degree,j.experienceMonths,b.encode(j.majors==null?List.of():j.majors),status);
        } else {
            require(j.revision!=null);
            check(id,admin);
            if (b.db.update("""
                UPDATE jobs SET title=?,description=?,company=?,city=?,salary=?,industry=?,scale=?,education=?,
                  experience_months=?,majors=?,status=COALESCE(?,status),revision=revision+1
                WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND visibility=? AND (owner_id IS NULL OR owner_id=?) AND revision=?
                """,j.title,j.description,j.company,j.city,j.salary,j.industry,j.scale,j.degree,j.experienceMonths,
                    b.encode(j.majors==null?List.of():j.majors),admin && j.status==null ? null : status,
                    id,visibility,uid(),j.revision)!=1) throw stale();
        }
        var required=new LinkedHashMap<Long,Boolean>();
        for (boolean must:List.of(true,false)) {
            var names=must?j.skills:j.bonus;
            if(names==null) continue;
            for(String skill:names) {
                var ids=b.db.queryForList("""
                    SELECT id FROM skills WHERE enabled=1 AND ? MEMBER OF (aliases)
                    """,Long.class,AdminController.normalize(skill));
                if(ids.isEmpty()) throw new Problem(400,"UNKNOWN_SKILL","请先在技能词典中启用所填技能");
                required.putIfAbsent(ids.get(0),must);
            }
        }
        List<Long> mustHave=new ArrayList<>(),bonus=new ArrayList<>();
        required.forEach((key,must)->(must?mustHave:bonus).add(key));
        b.db.update("UPDATE jobs SET required_ids=?,bonus_ids=? WHERE id=?",b.encode(mustHave),b.encode(bonus),id);
        if (admin) b.audit("SAVE","JOB",id);
        return detail(id,admin);
    }
    private void check(long id,boolean admin) {
        b.one("SELECT id FROM jobs WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND visibility=? AND (owner_id IS NULL OR (owner_id=? AND status='PUBLISHED')) FOR UPDATE",
                id,admin?"PUBLIC":"PRIVATE",uid());
    }
    @PostMapping("/jobs/private") @Transactional
    public ApiResponse<?> create(@Valid @RequestBody Job job) { return write(null,false,job); }
    @PatchMapping("/jobs/private/{id}") @Transactional
    public ApiResponse<?> edit(@PathVariable long id,@Valid @RequestBody Job job) { return write(id,false,job); }
    @DeleteMapping("/jobs/private/{id}") @Transactional
    public ApiResponse<?> remove(@PathVariable long id,@RequestParam int revision) {
        check(id,false);
        if (b.db.update("UPDATE jobs SET status='ARCHIVED',revision=revision+1 WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND owner_id=? AND revision=?",
                id,uid(),revision)!=1) throw stale();
        return ok(null);
    }
    @PostMapping("/admin/jobs") @Transactional
    public ApiResponse<?> publish(@Valid @RequestBody Job job) { return write(null,true,job); }
    @PatchMapping("/admin/jobs/{id}") @Transactional
    public ApiResponse<?> update(@PathVariable long id,@Valid @RequestBody Job job) { return write(id,true,job); }
    @PutMapping("/admin/jobs/{id}/status") @Transactional
    public ApiResponse<?> change(@PathVariable long id,@Valid @RequestBody Publish input) {
        check(id,true);
        if (b.db.update("UPDATE jobs SET status=?,revision=revision+1 WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND visibility='PUBLIC' AND revision=?",
                input.status.name(),id,input.revision)!=1) throw stale();
        b.audit(input.status.name(),"JOB",id);
        return detail(id,true);
    }
    @PutMapping("/jobs/{id}/favorite") @Transactional
    public ApiResponse<?> favorite(@PathVariable long id) {
        b.one("SELECT id FROM jobs WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND status='PUBLISHED' AND visibility='PUBLIC' FOR SHARE",id);
        b.db.update("INSERT INTO job_tracker(user_id,job_id) VALUES(?,?) ON DUPLICATE KEY UPDATE favorite=1",uid(),id);
        return ok(null);
    }
    @DeleteMapping("/jobs/{id}/favorite") @Transactional
    public ApiResponse<?> unfavorite(@PathVariable long id) {
        b.db.update("UPDATE job_tracker SET favorite=0 WHERE user_id=? AND job_id=?",uid(),id);
        prune(id);
        return ok(null);
    }

    enum Stage { SAVED,CONTACTED,APPLIED,REPLIED,INTERVIEW,CLOSED }
    record Tracking(@NotNull Stage stage,
            @Size(max=255) @Pattern(regexp="https://www[.]zhipin[.]com/job_detail/[a-zA-Z0-9_~-]{1,128}[.]html") String sourceUrl,
            @Size(max=500) String note,@Positive Long versionId) {}

    @PutMapping("/jobs/{id}/tracking") @Transactional
    public ApiResponse<?> track(@PathVariable long id,@Valid @RequestBody Tracking input) {
        b.one("""
            SELECT id FROM jobs WHERE id=? AND (demo_key IS NULL OR demo_key LIKE 'boss:%') AND status='PUBLISHED'
            AND (visibility='PUBLIC' OR owner_id=?) FOR SHARE
            """,id,uid());
        if(input.versionId!=null)
            b.one("""
                SELECT v.id FROM resume_versions v JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
                WHERE v.id=? AND v.user_id=? AND r.status!='ARCHIVED' FOR SHARE
                """,input.versionId,uid());
        b.db.update("""
            INSERT INTO job_tracker(user_id,job_id,favorite,stage,source_url,note,version_id)
            VALUES(?,?,0,?,?,?,?) AS n ON DUPLICATE KEY UPDATE stage=n.stage,source_url=n.source_url,
              note=n.note,version_id=n.version_id
            """,uid(),id,input.stage.name(),input.sourceUrl,input.note,input.versionId);
        return ok(null);
    }

    @GetMapping("/tracking")
    public ApiResponse<?> tracking() {
        return ok(b.db.queryForList("""
            SELECT CAST(t.job_id AS CHAR) jobId,t.stage,t.source_url sourceUrl,t.note,CAST(t.version_id AS CHAR) versionId,
              j.title,j.company,j.status,DATE_FORMAT(t.updated_at,'%Y-%m-%dT%H:%i:%s.%fZ') updatedAt
            FROM job_tracker t JOIN jobs j ON j.id=t.job_id
            WHERE (j.demo_key IS NULL OR j.demo_key LIKE 'boss:%') AND t.user_id=? AND t.stage IS NOT NULL AND (j.visibility='PUBLIC' OR j.owner_id=t.user_id)
            ORDER BY t.updated_at DESC,t.job_id DESC
            """,uid()));
    }

    private void prune(long id) {
        b.db.update("DELETE FROM job_tracker WHERE user_id=? AND job_id=? AND favorite=0 AND stage IS NULL",uid(),id);
    }
    @DeleteMapping("/jobs/{id}/tracking") @Transactional
    public ApiResponse<?> untrack(@PathVariable long id) {
        b.db.update("UPDATE job_tracker SET stage=NULL,source_url=NULL,note=NULL,version_id=NULL WHERE user_id=? AND job_id=?",uid(),id);
        prune(id);
        return ok(null);
    }
}
