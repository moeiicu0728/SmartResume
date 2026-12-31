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
import java.text.Normalizer;

@RestController
@RequestMapping("/api/v1/admin")
public class AdminController {
    private final Business b;
    private final CatalogMapper mapper;
    public AdminController(Business b,CatalogMapper mapper) { this.b=b; this.mapper=mapper; }
    enum State { ACTIVE,DISABLED }
    record Change(@NotNull State status) {}
    record Skill(@NotBlank @Size(max=80) String canonicalName,@NotBlank @Size(max=64) String category,
                 @NotNull @Size(max=64) List<@NotBlank @Size(max=100) String> aliases,@NotNull Boolean enabled) {}

    @GetMapping("/stats")
    public ApiResponse<?> stats() {
        return ok(b.one("""
            SELECT (SELECT COUNT(*) FROM users) users,
                (SELECT COUNT(*) FROM users WHERE status='ACTIVE') activeUsers,
                (SELECT COUNT(*) FROM jobs WHERE (demo_key IS NULL OR demo_key LIKE 'boss:%') AND visibility='PUBLIC' AND status='PUBLISHED') jobs,
                (SELECT COUNT(*) FROM resumes WHERE status!='ARCHIVED') resumes,
                (SELECT COUNT(*) FROM skills WHERE enabled=1) skills
            """));
    }
    @GetMapping("/stats/series")
    public ApiResponse<?> series(@RequestParam(defaultValue="7") int days) {
        require(days>=1 && days<=90);
        var start=java.time.LocalDate.now(java.time.ZoneOffset.UTC).minusDays(days-1L);
        return ok(b.db.queryForList("""
            WITH RECURSIVE dates(d) AS (
               SELECT CAST(? AS DATE) UNION ALL SELECT d+INTERVAL 1 DAY FROM dates WHERE d<UTC_DATE()
            ), accounts AS (
               SELECT DATE(created_at) d,COUNT(*) registrations FROM users WHERE created_at>=? GROUP BY d
            ), tasks AS (
               SELECT DATE(created_at) d,COUNT(*) finished,SUM(status='SUCCEEDED') succeeded
               FROM agent_runs WHERE created_at>=? AND status IN ('SUCCEEDED','FAILED') GROUP BY d
            ), calls AS (
               SELECT DATE(created_at) d,COUNT(*) amount,SUM(duration_ms) elapsed FROM activity_logs
               WHERE kind='AI' AND created_at>=? GROUP BY d
            )
            SELECT DATE_FORMAT(dates.d,'%Y-%m-%d') day,COALESCE(registrations,0) registrations,
               COALESCE(finished,0) finished,COALESCE(succeeded,0) succeeded,
               COALESCE(amount,0) calls,COALESCE(elapsed,0) elapsed
            FROM dates LEFT JOIN accounts USING (d) LEFT JOIN tasks USING (d) LEFT JOIN calls USING (d)
            ORDER BY dates.d
            """,start,start,start,start));
    }
    @GetMapping("/users")
    public ApiResponse<?> users(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size,
             @RequestParam(defaultValue="") String email,@RequestParam(required=false) State status) {
        require(email.length()<=254);
        return result(mapper.users(page(page,size),email,Objects.toString(status,"")));
    }
    @PatchMapping("/users/{id}/status") @Transactional
    public ApiResponse<?> status(@PathVariable long id,@Valid @RequestBody Change change) {
        var admins=b.db.queryForList("SELECT id FROM users WHERE role='ADMIN' AND status='ACTIVE' ORDER BY id FOR UPDATE",Long.class);
        if (!admins.contains(uid())) throw new Problem(403,"FORBIDDEN","无权操作");
        if (id==uid() && change.status==State.DISABLED)
            throw new Problem(409,"ADMIN_PROTECTED","不能停用当前账号或最后一名管理员");
        b.one("SELECT id FROM users WHERE id=? FOR UPDATE",id);
        b.db.update("UPDATE users SET status=?,token_version=token_version+1 WHERE id=? AND status!=?",
                change.status.name(),id,change.status.name());
        b.audit(change.status.name(),"USER",id);
        return ok(null);
    }
    @GetMapping("/skills")
    public ApiResponse<?> skills(@RequestParam(defaultValue="1") int page,@RequestParam(defaultValue="20") int size,
                                @RequestParam(defaultValue="") String keyword) {
        require(keyword.length()<=100);
        var rows=mapper.skills(page(page,size),keyword);
        for (var row:rows.getRecords()) row.put("aliases",row.containsKey("aliases")?b.decode(row.get("aliases")):List.of());
        return result(rows);
    }
    static String normalize(String name) {
        String value=Normalizer.normalize(name,Normalizer.Form.NFKC).strip().toLowerCase(Locale.ROOT).replaceAll("\\s+"," ");
        require(!value.isBlank() && value.length()<=100);
        return value;
    }
    @PostMapping("/skills") @Transactional
    public ApiResponse<?> create(@Valid @RequestBody Skill input) {
        long id=b.insert("INSERT INTO skills(canonical_name,category,enabled,aliases) VALUES(?,?,?,JSON_ARRAY(?))",
                input.canonicalName.strip(),input.category.strip(),input.enabled,normalize(input.canonicalName));
        return aliases(id,input);
    }
    @PatchMapping("/skills/{id}") @Transactional
    public ApiResponse<?> edit(@PathVariable long id,@Valid @RequestBody Skill input) {
        b.one("SELECT id FROM skills WHERE id=? FOR UPDATE",id);
        b.db.update("UPDATE skills SET canonical_name=?,category=?,enabled=? WHERE id=?",
                input.canonicalName.strip(),input.category.strip(),input.enabled,id);
        return aliases(id,input);
    }
    private ApiResponse<?> aliases(long id,Skill input) {
        var names=new LinkedHashSet<String>();
        names.add(normalize(input.canonicalName));
        input.aliases.forEach(a->names.add(normalize(a)));
        b.db.update("UPDATE skills SET aliases=? WHERE id=?",b.encode(names),id);
        b.audit("SAVE","SKILL",id);
        return ok(Map.of("id",Long.toString(id),"canonicalName",input.canonicalName,"category",input.category,
                "aliases",names,"enabled",input.enabled));
    }
}
