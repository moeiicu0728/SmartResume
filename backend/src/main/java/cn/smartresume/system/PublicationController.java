package cn.smartresume.system;

import cn.smartresume.common.ApiResponse;
import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import jakarta.validation.Valid;
import jakarta.validation.constraints.*;
import java.math.BigDecimal;
import java.util.*;
import org.springframework.transaction.annotation.Transactional;
import org.springframework.web.bind.annotation.*;

import static cn.smartresume.common.ApiResponse.ok;
import static cn.smartresume.common.Problem.*;

/** 仅发布本地已支持的模板布局和评分版本。布局代码与渲染器一一对应。 */
@RestController
@RequestMapping("/api/v1/admin")
public class PublicationController {
    private final Business b;
    public PublicationController(Business b) { this.b=b; }

    record Weights(@Positive int baseVersion,
            @NotNull @Size(min=5,max=5) List<@NotNull @DecimalMin("0") @DecimalMax("100") @Digits(integer=3,fraction=2) BigDecimal> weights) {}
    record Activate(@Positive int baseVersion) {}

    @GetMapping("/matching-policies")
    public ApiResponse<?> list() {
        var rows=b.db.queryForList("""
            SELECT CAST(id AS CHAR) id,version,active,skill_weight skill,project_weight project,
            experience_weight experience,education_weight education,major_weight major,
            DATE_FORMAT(created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt FROM matching_policies ORDER BY version DESC
            """);
        return ok(rows);
    }

    private void unpublish(int expected) {
        if(b.db.update("UPDATE matching_policies SET active=0 WHERE version=? AND active=1",expected)!=1)
            throw stale();
    }
    @PostMapping("/matching-policies") @Transactional
    public ApiResponse<?> publish(@Valid @RequestBody Weights form) {
        BigDecimal total=form.weights.stream().reduce(BigDecimal.ZERO,BigDecimal::add);
        if(total.compareTo(BigDecimal.valueOf(100))!=0) throw new Problem(400,"INVALID_WEIGHT","五项权重之和须为 100%");
        unpublish(form.baseVersion);
        int next=b.db.queryForObject("SELECT MAX(version)+1 FROM matching_policies",Integer.class);
        var args=new ArrayList<Object>();
        args.add(next); args.addAll(form.weights);
        long id=b.insert("""
            INSERT INTO matching_policies(version,skill_weight,project_weight,experience_weight,education_weight,major_weight,active)
            VALUES(?,?,?,?,?,?,1)
            """,args.toArray());
        b.audit("PUBLISH","MATCHING_POLICY",id);
        return ok(Map.of("id",Long.toString(id),"version",next));
    }
    @PutMapping("/matching-policies/{id}/activate") @Transactional
    public ApiResponse<?> activate(@PathVariable long id,@Valid @RequestBody Activate body) {
        unpublish(body.baseVersion);
        if(b.db.update("UPDATE matching_policies SET active=1 WHERE id=?",id)!=1) throw missing();
        b.audit("ACTIVATE","MATCHING_POLICY",id);
        return ok(null);
    }

    record Template(@Pattern(regexp="classic|minimal|modern") @NotBlank String code,@Positive int baseVersion,
        @NotBlank @Size(max=80) String name,@NotBlank @Size(max=160) String description) {}
    record Enabled(@NotNull Boolean enabled) {}
    @GetMapping("/templates")
    public ApiResponse<?> templates() {
        return ok(b.db.queryForList("""
            SELECT CAST(id AS CHAR) id,code,name,version,enabled,layout->>'$.color' color,
                   layout->>'$.description' description FROM resume_templates ORDER BY code,version DESC
            """));
    }
    private void lockTemplates() {
        b.db.queryForList("SELECT id FROM resume_templates ORDER BY id FOR UPDATE",Long.class);
    }
    @PostMapping("/templates") @Transactional
    public ApiResponse<?> publishTemplate(@Valid @RequestBody Template input) {
        if((input.name+input.description).matches("(?is).*(?:[<>]|://|javascript:|data:).*")) throw invalid();
        lockTemplates();
        var latest=b.one("""
            SELECT version,layout->>'$.color' color FROM resume_templates WHERE code=? ORDER BY version DESC LIMIT 1
            """,input.code);
        if(((Number)latest.get("version")).intValue()!=input.baseVersion) throw stale();
        var layout=Map.of("color",latest.get("color"),"description",input.description.strip());
        b.db.update("UPDATE resume_templates SET enabled=0 WHERE code=?",input.code);
        long id=b.insert("INSERT INTO resume_templates(code,version,name,layout,enabled) VALUES(?,?,?,?,1)",
            input.code,input.baseVersion+1,input.name.strip(),b.encode(layout));
        b.audit("PUBLISH","TEMPLATE",id);
        return ok(Map.of("id",Long.toString(id),"version",input.baseVersion+1));
    }
    @PatchMapping("/templates/{id}/status") @Transactional
    public ApiResponse<?> status(@PathVariable long id,@Valid @RequestBody Enabled value) {
        lockTemplates();
        var row=b.one("SELECT code FROM resume_templates WHERE id=? AND code IN ('classic','minimal','modern')",id);
        if(value.enabled) b.db.update("UPDATE resume_templates SET enabled=0 WHERE code=?",row.get("code"));
        else if(b.db.queryForObject("SELECT COUNT(*) FROM resume_templates WHERE enabled=1 AND id<>?",Integer.class,id)==0)
            throw new Problem(409,"LAST_TEMPLATE","请至少保留一个可用模板");
        b.db.update("UPDATE resume_templates SET enabled=? WHERE id=?",value.enabled,id);
        b.audit(value.enabled?"ENABLE":"DISABLE","TEMPLATE",id);
        return ok(null);
    }
}
