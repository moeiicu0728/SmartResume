package cn.smartresume.knowledge;

import cn.smartresume.common.Business;
import cn.smartresume.common.Problem;
import cn.smartresume.system.AiClient;
import cn.smartresume.system.ModelPolicy;
import cn.smartresume.system.PersonalModels;
import com.fasterxml.jackson.databind.JsonNode;
import org.springframework.stereotype.Service;
import java.util.HashMap;

/** 管理端测试和用户报告共用发布清单、运行策略与脱敏计量。 */
@Service
class KnowledgeSearch {
    private final Business b;
    private final AiClient ai;
    private final ModelPolicy policies;
    private final PersonalModels models;

    KnowledgeSearch(Business b, AiClient ai, ModelPolicy policies,PersonalModels models) {
        this.models=models;
        this.b=b;
        this.ai=ai;
        this.policies=policies;
    }

    JsonNode find(String category, String query, Integer topK, Double threshold, boolean generate) {
        var keys=b.db.queryForList("""
            SELECT index_key FROM knowledge_documents WHERE index_status='READY' AND index_key IS NOT NULL
            AND (?='' OR category=?)
            """,String.class,category,category);
        var args=new HashMap<String,Object>();
        args.put("keys",keys);
        args.put("query",query);
        args.put("top_k",topK);
        args.put("threshold",threshold);
        args.put("generate",generate);
        var policy=policies.current();
        if(generate && !Boolean.TRUE.equals(policy.policy().get("enabled")))
            throw new Problem(409,"MODEL_DISABLED","模型已停用，请关闭生成选项");
        args.put("policy",policy.policy());
        if(generate && Boolean.TRUE.equals(models.status().get("authorized"))) {
            var personal=models.current();
            if(personal!=null) args.put("personal",personal);
        }
        var result=ai.knowledge("search",args);
        if(result instanceof com.fasterxml.jackson.databind.node.ObjectNode data && data.has("usage"))
            for(var item:data.remove("usage")) policies.record(null,policy,item);
        return result;
    }
}
