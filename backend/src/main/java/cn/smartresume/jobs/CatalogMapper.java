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
          j.visibility,j.status,j.revision,COALESCE(majors,JSON_ARRAY()) majors,
          EXISTS(SELECT 1 FROM job_favorites f WHERE f.user_id=#{uid} AND f.job_id=j.id) favorite,
          (SELECT JSON_ARRAYAGG(s.canonical_name) FROM skills s JOIN job_skills k ON k.skill_id=s.id
             WHERE k.job_id=j.id AND s.enabled=1 AND k.required_skill=1) skills,
          (SELECT JSON_ARRAYAGG(s.canonical_name) FROM skills s JOIN job_skills k ON k.skill_id=s.id
             WHERE k.job_id=j.id AND s.enabled=1 AND k.required_skill=0) bonus
        FROM jobs j
        WHERE ((#{admin}=TRUE AND visibility='PUBLIC') OR (#{admin}=FALSE AND status='PUBLISHED'
               AND (visibility='PUBLIC' OR owner_id=#{uid})))
        """;
    @Select(JOBS+" AND j.id=#{id}")
    Map<String,Object> job(long uid,boolean admin,long id);

    @Select(JOBS+"""
        AND (#{scope}='ALL' OR visibility=#{scope} OR (#{scope}='FAVORITE' AND EXISTS
            (SELECT 1 FROM job_favorites f WHERE f.user_id=#{uid} AND f.job_id=j.id)))
        AND (#{city}='' OR city=#{city}) AND (#{status}='' OR status=#{status})
        AND (#{skillId}=0 OR EXISTS(SELECT 1 FROM job_skills k WHERE k.job_id=j.id AND k.skill_id=#{skillId}))
        AND (#{keyword}='' OR LOCATE(#{keyword},CONCAT_WS(' ',title,company,description,city))>0
          OR EXISTS(SELECT 1 FROM skill_aliases a JOIN job_skills k ON k.skill_id=a.skill_id
            WHERE k.job_id=j.id AND LOCATE(#{keyword},a.alias_norm)>0))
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
          (SELECT JSON_ARRAYAGG(alias_norm) FROM skill_aliases a WHERE a.skill_id=s.id) aliases
        FROM skills s WHERE LOCATE(#{keyword},canonical_name)>0 OR EXISTS
        (SELECT 1 FROM skill_aliases a WHERE a.skill_id=s.id AND LOCATE(#{keyword},alias_norm)>0)
        ORDER BY id DESC
        """)
    Page<Map<String,Object>> skills(Page<?> p,String keyword);
}
