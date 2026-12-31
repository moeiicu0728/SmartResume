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
            SELECT CAST(id AS CHAR) id,version,enabled active,CAST(payload->>'$[0]' AS DECIMAL(5,2)) skill,CAST(payload->>'$[1]' AS DECIMAL(5,2)) project,
            CAST(payload->>'$[2]' AS DECIMAL(5,2)) experience,CAST(payload->>'$[3]' AS DECIMAL(5,2)) education,CAST(payload->>'$[4]' AS DECIMAL(5,2)) major,
            DATE_FORMAT(created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt FROM config_versions WHERE kind='POLICY' ORDER BY version DESC
            """);
        return ok(rows);
    }

    private void unpublish(int expected) {
        if(b.db.update("UPDATE config_versions SET enabled=0 WHERE kind='POLICY' AND version=? AND enabled=1",expected)!=1)
            throw stale();
    }
    @PostMapping("/matching-policies") @Transactional
    public ApiResponse<?> publish(@Valid @RequestBody Weights form) {
        BigDecimal total=form.weights.stream().reduce(BigDecimal.ZERO,BigDecimal::add);
        if(total.compareTo(BigDecimal.valueOf(100))!=0) throw new Problem(400,"INVALID_WEIGHT","五项权重之和须为 100%");
        unpublish(form.baseVersion);
        int next=b.db.queryForObject("SELECT MAX(version)+1 FROM config_versions WHERE kind='POLICY'",Integer.class);
        var args=new ArrayList<Object>();
        args.add(next); args.addAll(form.weights);
        long id=b.insert("""
            INSERT INTO config_versions(kind,code,version,payload,enabled)
            VALUES('POLICY','match',?,JSON_ARRAY(?,?,?,?,?),1)
            """,args.toArray());
        b.audit("PUBLISH","MATCHING_POLICY",id);
        return ok(Map.of("id",Long.toString(id),"version",next));
    }
    @PutMapping("/matching-policies/{id}/activate") @Transactional
    public ApiResponse<?> activate(@PathVariable long id,@Valid @RequestBody Activate body) {
        unpublish(body.baseVersion);
        if(b.db.update("UPDATE config_versions SET enabled=1 WHERE kind='POLICY' AND id=?",id)!=1) throw missing();
        b.audit("ACTIVATE","MATCHING_POLICY",id);
        return ok(null);
    }

    record Template(@Pattern(regexp="classic|minimal|modern") @NotBlank String code,@Positive int baseVersion,
        @NotBlank @Size(max=80) String name,@NotBlank @Size(max=160) String description) {}
    record Enabled(@NotNull Boolean enabled) {}
    @GetMapping("/templates")
    public ApiResponse<?> templates() {
        return ok(b.db.queryForList("""
            SELECT CAST(id AS CHAR) id,code,name,version,enabled,payload->>'$.color' color,
                   payload->>'$.description' description FROM config_versions WHERE kind='TEMPLATE' ORDER BY code,version DESC
            """));
    }
    private void lockTemplates() {
        b.db.queryForList("SELECT id FROM config_versions WHERE kind='TEMPLATE' ORDER BY id FOR UPDATE",Long.class);
    }
    @PostMapping("/templates") @Transactional
    public ApiResponse<?> publishTemplate(@Valid @RequestBody Template input) {
        if((input.name+input.description).matches("(?is).*(?:[<>]|://|javascript:|data:).*")) throw invalid();
        lockTemplates();
        var latest=b.one("""
            SELECT version,payload->>'$.color' color FROM config_versions WHERE kind='TEMPLATE' AND code=? ORDER BY version DESC LIMIT 1
            """,input.code);
        if(((Number)latest.get("version")).intValue()!=input.baseVersion) throw stale();
        var layout=Map.of("color",latest.get("color"),"description",input.description.strip());
        b.db.update("UPDATE config_versions SET enabled=0 WHERE kind='TEMPLATE' AND code=?",input.code);
        long id=b.insert("INSERT INTO config_versions(kind,code,version,name,payload,enabled) VALUES('TEMPLATE',?,?,?,?,1)",
            input.code,input.baseVersion+1,input.name.strip(),b.encode(layout));
        b.audit("PUBLISH","TEMPLATE",id);
        return ok(Map.of("id",Long.toString(id),"version",input.baseVersion+1));
    }
    @PatchMapping("/templates/{id}/status") @Transactional
    public ApiResponse<?> status(@PathVariable long id,@Valid @RequestBody Enabled value) {
        lockTemplates();
        var row=b.one("SELECT code FROM config_versions WHERE kind='TEMPLATE' AND id=? AND code IN ('classic','minimal','modern')",id);
        if(value.enabled) b.db.update("UPDATE config_versions SET enabled=0 WHERE kind='TEMPLATE' AND code=?",row.get("code"));
        else if(b.db.queryForObject("SELECT COUNT(*) FROM config_versions WHERE kind='TEMPLATE' AND enabled=1 AND id<>?",Integer.class,id)==0)
            throw new Problem(409,"LAST_TEMPLATE","请至少保留一个可用模板");
        b.db.update("UPDATE config_versions SET enabled=? WHERE kind='TEMPLATE' AND id=?",value.enabled,id);
        b.audit(value.enabled?"ENABLE":"DISABLE","TEMPLATE",id);
        return ok(null);
    }
}
