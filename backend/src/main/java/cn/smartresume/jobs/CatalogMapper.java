package cn.smartresume.jobs;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import java.util.Map;
import org.apache.ibatis.annotations.*;

@Mapper
public interface CatalogMapper {
    String JOBS="""
        SELECT CAST(j.id AS CHAR) id,j.title,j.description,COALESCE(company,'') company,COALESCE(city,'') city,
          COALESCE(salary,'面议') salary,COALESCE(industry,'未注明') industry,COALESCE(scale,'未注明') scale,
          COALESCE(education,'不限') degree,COALESCE(experience_months,0) experienceMonths,
          IF(j.demo_key LIKE 'boss:%',SUBSTRING(j.demo_key,6),NULL) bossKey,
          j.visibility,j.status,j.revision,COALESCE(majors,JSON_ARRAY()) majors,
          EXISTS(SELECT 1 FROM job_tracker f WHERE f.favorite=1 AND f.user_id=#{uid} AND f.job_id=j.id) favorite,
          (SELECT JSON_ARRAYAGG(s.canonical_name) FROM skills s WHERE s.enabled=1 AND s.id MEMBER OF (j.required_ids)) skills,
          (SELECT JSON_ARRAYAGG(s.canonical_name) FROM skills s WHERE s.enabled=1 AND s.id MEMBER OF (j.bonus_ids)) bonus
        FROM jobs j
        WHERE (j.demo_key IS NULL OR j.demo_key LIKE 'boss:%') AND ((#{admin}=TRUE AND visibility='PUBLIC') OR (#{admin}=FALSE AND status='PUBLISHED'
               AND (visibility='PUBLIC' OR owner_id=#{uid})))
        """;
    @Select(JOBS+" AND j.id=#{id}")
    Map<String,Object> job(long uid,boolean admin,long id);

    @Select(JOBS+"""
        AND (#{scope}='ALL' OR visibility=#{scope} OR (#{scope}='FAVORITE' AND EXISTS
            (SELECT 1 FROM job_tracker f WHERE f.favorite=1 AND f.user_id=#{uid} AND f.job_id=j.id)))
        AND (#{city}='' OR city=#{city}) AND (#{status}='' OR status=#{status})
        AND (#{skillId}=0 OR #{skillId} MEMBER OF (j.required_ids) OR #{skillId} MEMBER OF (j.bonus_ids))
        AND (#{keyword}='' OR LOCATE(#{keyword},CONCAT_WS(' ',title,company,description,city))>0
          OR EXISTS(SELECT 1 FROM skills s JOIN JSON_TABLE(s.aliases,'$[*]' COLUMNS(alias_norm VARCHAR(100) PATH '$')) a ON TRUE
            WHERE (s.id MEMBER OF (j.required_ids) OR s.id MEMBER OF (j.bonus_ids)) AND LOCATE(#{keyword},a.alias_norm)>0))
        ORDER BY j.updated_at DESC,j.id DESC
        """)
    Page<Map<String,Object>> jobs(Page<?> p,long uid,boolean admin,String scope,String city,String status,long skillId,String keyword);

    @Select("""
        SELECT CAST(id AS CHAR) id,email,display_name displayName,role,status,
        DATE_FORMAT(created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt FROM users
        WHERE LOCATE(#{email},email)>0 AND (#{status}='' OR status=#{status}) ORDER BY id DESC
        """)
    Page<Map<String,Object>> users(Page<?> p,String email,String status);

    @Select("""
        SELECT CAST(id AS CHAR) id,canonical_name canonicalName,category,enabled,
          s.aliases
        FROM skills s WHERE LOCATE(#{keyword},canonical_name)>0 OR EXISTS
        (SELECT 1 FROM JSON_TABLE(s.aliases,'$[*]' COLUMNS(alias_norm VARCHAR(100) PATH '$')) a WHERE LOCATE(#{keyword},alias_norm)>0)
        ORDER BY id DESC
        """)
    Page<Map<String,Object>> skills(Page<?> p,String keyword);
}
