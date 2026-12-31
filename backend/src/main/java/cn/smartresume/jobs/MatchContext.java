package cn.smartresume.jobs;

import cn.smartresume.common.Business;
import java.time.YearMonth;
import java.time.ZoneOffset;
import java.util.*;

/** Agent 与独立匹配报告共享同一份可信特征定义。 */
public final class MatchContext {
    private MatchContext() {}
    public static Map<String,Object> policy(Business b) {
        return b.one("""
            SELECT id,version,CAST(payload->>'$[0]' AS DECIMAL(5,2)) skill_weight, CAST(payload->>'$[1]' AS DECIMAL(5,2)) project_weight, CAST(payload->>'$[2]' AS DECIMAL(5,2)) experience_weight, CAST(payload->>'$[3]' AS DECIMAL(5,2)) education_weight, CAST(payload->>'$[4]' AS DECIMAL(5,2)) major_weight
            FROM config_versions WHERE kind='POLICY' AND enabled=1
            """);
    }
    public static Map<String,Object> inputs(Business b,Map<String,Object> policy) {
        var dictionary=new TreeMap<String,List<String>>();
        b.db.query("""
            SELECT canonical_name,alias_norm FROM skills s JOIN JSON_TABLE(s.aliases,'$[*]' COLUMNS(alias_norm VARCHAR(100) PATH '$')) a ON TRUE
            WHERE enabled=1 ORDER BY canonical_name,alias_norm
            """,(org.springframework.jdbc.core.RowCallbackHandler)rs->
                dictionary.computeIfAbsent(rs.getString(1),k->new ArrayList<>()).add(rs.getString(2)));
        return Map.of("dictionary",dictionary,"as_of",YearMonth.now(ZoneOffset.UTC).toString(),
            "weights",Map.of("技能",policy.get("skill_weight"),"项目",policy.get("project_weight"),
            "经验",policy.get("experience_weight"),"学历",policy.get("education_weight"),"专业",policy.get("major_weight")));
    }
    public static Map<String,Object> job(Business b, Map<String,Object> source) {
        var j=new HashMap<>(source);
        j.keySet().retainAll(Set.of("id","title","city","salary","description","experienceMonths","skills","bonus","degree","majors","revision"));
        for(String k:List.of("skills","bonus","majors"))
            j.put(k,j.get(k)==null?List.of():b.decode(j.get(k)));
        return j;
    }
}
