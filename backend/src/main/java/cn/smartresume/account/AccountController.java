package cn.smartresume.account;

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
import cn.smartresume.resume.Uploads;
import cn.smartresume.agent.ConversationMemory;
import jakarta.servlet.http.HttpServletRequest;
import org.springframework.web.multipart.MultipartFile;
import org.springframework.http.*;

@RestController
@RequestMapping("/api/v1")
public class AccountController {
    private final Business b;
    private final Credentials auth;
    private final Uploads files;
    private final ConversationMemory memory;
    public AccountController(Business b,Credentials auth,Uploads files,ConversationMemory memory) {
        this.memory=memory;
        this.b=b; this.auth=auth; this.files=files;
    }

    record Register(@NotBlank @Email @Size(max=254) String email,@NotBlank @Size(max=72) String password,
                    @NotBlank @Size(max=64) String displayName) {}
    record Login(@NotBlank @Email @Size(max=254) String email,@NotBlank @Size(max=72) String password) {}
    record Change(@NotBlank @Size(max=72) String oldPassword,@NotBlank @Size(max=72) String newPassword) {}
    record Preferences(@NotNull @Size(max=8) List<@NotBlank @Size(max=32) String> roles,
                       @NotNull @Size(max=8) List<@NotBlank @Size(max=32) String> cities,
                       @NotBlank @Size(max=64) String writingStyle,@NotNull Boolean memoryEnabled,
                       @NotNull Boolean externalAiEnabled,
                       @Min(0) @Max(1000000) Integer expectedSalary,
                       @Size(max=8) List<@NotBlank @Size(max=32) String> directions,
                       @Pattern(regexp="不限|全职|实习|兼职|远程|灵活就业") String workType) {}
    record Profile(@NotBlank @Size(max=64) String displayName,@Valid Preferences preferences) {}

    private Map<String,Object> profile(long id) {
        return b.one("""
            SELECT CAST(id AS CHAR) id,email,display_name displayName,role,avatar IS NOT NULL hasAvatar,
             (SELECT CAST(id AS CHAR) FROM resumes WHERE user_id=u.id AND primary_flag=1) primaryId
             FROM users u WHERE id=?
            """,id);
    }

    @PostMapping("/auth/register") @Transactional
    public ApiResponse<?> register(@Valid @RequestBody Register input,HttpServletRequest req) {
        auth.limit(req.getRemoteAddr());
        long id=b.insert("INSERT INTO users(email,password_hash,display_name) VALUES(?,?,?)",
                input.email.strip().toLowerCase(Locale.ROOT),auth.hash(input.password),input.displayName.strip());
        return ok(profile(id));
    }
    @PostMapping("/auth/login")
    public ApiResponse<?> login(@Valid @RequestBody Login input,HttpServletRequest req) {
        auth.limit(req.getRemoteAddr());
        var rows=b.db.queryForList("SELECT id,password_hash,status,role,token_version FROM users WHERE email=?",
                input.email.strip().toLowerCase(Locale.ROOT));
        var row=rows.isEmpty() ? Map.<String,Object>of() : rows.get(0);
        if (!auth.matches(input.password,(String)row.get("password_hash")) || !"ACTIVE".equals(row.get("status")))
            throw new Problem(401,"BAD_CREDENTIALS","邮箱或密码错误，或账号不可用");
        String id=row.get("id").toString();
        return ok(auth.issue(id,row.get("role").toString(),((Number)row.get("token_version")).intValue(),
                profile(Long.parseLong(id))));
    }
    @PostMapping("/auth/logout")
    public ApiResponse<?> logout() {
        b.db.update("UPDATE users SET token_version=token_version+1 WHERE id=?",uid());
        return ok(null);
    }
    @PutMapping("/me/password") @Transactional
    public ApiResponse<?> password(@Valid @RequestBody Change input,HttpServletRequest req) {
        auth.limit(req.getRemoteAddr());
        var hash=b.db.queryForObject("SELECT password_hash FROM users WHERE id=? FOR UPDATE",String.class,uid());
        if (!auth.matches(input.oldPassword,hash)) throw new Problem(400,"BAD_PASSWORD","原密码不正确");
        require(!input.oldPassword.equals(input.newPassword));
        b.db.update("UPDATE users SET password_hash=?, token_version=token_version+1 WHERE id=?",auth.hash(input.newPassword),uid());
        return ok(null);
    }
    @GetMapping("/me")
    public ApiResponse<?> me() { return ok(profile(uid())); }
    @PatchMapping("/me") @Transactional
    public ApiResponse<?> edit(@Valid @RequestBody Profile input) {
        b.db.update("UPDATE users SET display_name=? WHERE id=?",input.displayName.strip(),uid());
        if (input.preferences!=null) save(input.preferences);
        return me();
    }
    @GetMapping("/me/preferences")
    public ApiResponse<?> preferences() {
        var prefs=b.db.queryForList("SELECT targets,writing_style,memory_enabled,external_ai_enabled FROM users WHERE id=?",uid());
        if (prefs.isEmpty()) return ok(new Preferences(List.of(),List.of(),"专业简洁",false,false,0,List.of(),"不限"));
        var p=prefs.get(0);
        var targets=(com.fasterxml.jackson.databind.JsonNode)b.decode(p.get("targets"));
        return ok(Map.of("roles",targets.path("roles"),"cities",targets.path("cities"),
                "expectedSalary",targets.path("expectedSalary").asInt(0),"workType",targets.path("workType").asText("不限"),
                "directions",targets.has("directions")?targets.get("directions"):List.of(),
                "writingStyle",p.get("writing_style"),"memoryEnabled",p.get("memory_enabled"),
                "externalAiEnabled",p.get("external_ai_enabled")));
    }
    @PutMapping("/me/preferences") @Transactional
    public ApiResponse<?> save(@Valid @RequestBody Preferences p) {
        memory.lockUser();
        b.db.update("""
            UPDATE users SET targets=?,writing_style=?,memory_enabled=?,external_ai_enabled=? WHERE id=?
            """,b.encode(Map.of("roles",p.roles,"cities",p.cities,"directions",p.directions==null?List.of():p.directions,
                     "expectedSalary",Objects.requireNonNullElse(p.expectedSalary,0),"workType",Objects.toString(p.workType,"不限"))),p.writingStyle,p.memoryEnabled,p.externalAiEnabled,uid());
        return ok(p);
    }
    @DeleteMapping("/me/memory") @Transactional
    public ApiResponse<?> forget() {
        memory.clearAll();
        b.db.update("""
            UPDATE users SET memory_enabled=0,writing_style='专业简洁',
            targets=JSON_OBJECT('roles',JSON_ARRAY(),'cities',JSON_ARRAY(),'directions',JSON_ARRAY())
            WHERE id=?
            """,uid());
        return preferences();
    }

    @DeleteMapping("/me/preferences") @Transactional
    public ApiResponse<?> clear() {
        b.db.update("UPDATE users SET external_ai_enabled=0 WHERE id=?",uid());
        return forget();
    }
    @PostMapping("/me/avatar") @Transactional
    public ApiResponse<?> avatar(@RequestParam MultipartFile file) {
        byte[] png=files.avatar(file);
        b.db.update("UPDATE users SET avatar=? WHERE id=?",png,uid());
        return me();
    }
    @GetMapping("/me/avatar")
    public ResponseEntity<byte[]> avatar() {
        var row=b.one("SELECT avatar payload FROM users WHERE id=? AND avatar IS NOT NULL",uid());
        return ResponseEntity.ok().contentType(MediaType.IMAGE_PNG).body((byte[])row.get("payload"));
    }
    @GetMapping("/dashboard")
    public ApiResponse<?> dashboard() {
        return ok(b.one("""
            SELECT COUNT(*) resumeCount, CAST((SELECT id FROM resumes WHERE user_id=? AND status!='ARCHIVED'
             ORDER BY updated_at DESC,id DESC LIMIT 1) AS CHAR) lastResume,
             (SELECT COUNT(*) FROM job_tracker f JOIN jobs j ON j.id=f.job_id WHERE user_id=? AND f.favorite AND (j.demo_key IS NULL OR j.demo_key LIKE 'boss:%') AND j.status='PUBLISHED') favorites
             FROM resumes WHERE user_id=? AND status!='ARCHIVED'
            """,uid(),uid(),uid()));
    }
}
