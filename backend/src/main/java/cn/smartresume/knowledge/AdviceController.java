package cn.smartresume.knowledge;

import cn.smartresume.common.ApiResponse;
import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import com.fasterxml.jackson.databind.JsonNode;
import jakarta.validation.Valid;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import java.util.List;
import java.util.Map;
import org.springframework.web.bind.annotation.*;

import static cn.smartresume.common.Business.uid;

/** 只从本人报告选取写作主题。接口不接受提示词，不向模型发送分数、ID 或原文。 */
@RestController
@RequestMapping("/api/v1/advice")
public class AdviceController {
    enum Kind { MATCH, DIAGNOSIS, POLISH }
    record Input(@NotNull Kind type, @Positive long reportId, boolean generate) {}

    private final Business b;
    private final KnowledgeSearch search;

    public AdviceController(Business b, KnowledgeSearch search) {
        this.b=b;
        this.search=search;
    }

    @PostMapping
    public ApiResponse<?> explain(@Valid @RequestBody Input input) {
        var row=b.one("""
            SELECT IF(a.task_type='MATCH',p.details,a.result_json) details
            FROM agent_runs a
            JOIN resume_versions v ON a.version_id=v.id AND a.user_id=v.user_id
            JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
            LEFT JOIN analysis_reports p ON a.id=p.run_id AND p.user_id=a.user_id AND p.report_type='MATCH'
            WHERE a.user_id=? AND a.task_type=? AND a.status='SUCCEEDED'
              AND r.status!='ARCHIVED' AND a.conversation_id IS NULL
              AND IF(a.task_type='MATCH',p.id,a.id)=?
            """,uid(),input.type.name(),input.reportId);
        if (input.generate && !Boolean.TRUE.equals(b.db.queryForObject("""
            SELECT EXISTS(SELECT 1 FROM user_preferences WHERE user_id=? AND external_ai_enabled=1)
            """,Boolean.class,uid()))) {
            throw new Problem(403,"CONSENT_REQUIRED","请先在个人设置中允许外部模型访问");
        }
        String focus=topic(input.type,(JsonNode)b.decode(row.get("details")));
        var result=search.find("",focus+"。请根据资料给出两条具体的简历修改建议，不虚构个人经历、数字或评分。",3,null,input.generate);
        return ApiResponse.ok(Map.of("focus",focus,"result",result));
    }

    private static String topic(Kind type, JsonNode result) {
        if(type==Kind.POLISH)
            return result.path("warnings").isEmpty()
                ? "简历写作规范，如何精简表达并核对项目经历中的个人贡献"
                : "项目经历写作技巧，如何在证据不足时使用 STAR 法则说明行动和成果";
        if(type==Kind.DIAGNOSIS) {
            var weak=List.of("信息完整度","经历描述","成果依据","技能佐证");
            int min=100;
            String reason="简历写作规范";
            for(var metric:result.path("metrics")) {
                String label=metric.path("label").asText();
                if (weak.contains(label) && metric.path("score").asInt(100)<min) {
                    reason=label;
                    min=metric.path("score").asInt();
                }
            }
            return "简历常见问题，如何改善"+reason+"并保留真实证据";
        }
        double largest=0;
        String area="用项目经历证明匹配的技能";
        var topics=Map.of("技能","用真实的项目案例佐证专业技能","项目","用 STAR 法则说明与岗位相关的项目经历",
            "经验","区分实习和正式工作经历并展示贡献","学历","准确填写教育背景和课程实践","专业","展示专业背景与岗位要求的关联");
        for(String key:List.of("技能","项目","经验","学历","专业")) {
            var score=result.path("dimension_scores").path(key);
            double gap=score.isNumber()?(100-score.asDouble())*result.path("weights").path(key).asDouble():0;
            if(gap>largest) {
                largest=gap;
                area=topics.get(key);
            }
        }
        return "岗位匹配与简历写作，如何"+area;
    }
}
