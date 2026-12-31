package cn.smartresume.resume;

import com.baomidou.mybatisplus.extension.plugins.pagination.Page;
import java.util.Map;
import org.apache.ibatis.annotations.*;

@Mapper
public interface ResumeMapper {
    String SELECT="""
        SELECT CAST(r.id AS CHAR) id,title,status,revision,t.code templateId,
          DATE_FORMAT(r.updated_at,'%Y-%m-%dT%H:%i:%s.%fZ') updatedAt,
          r.source_format sourceFormat
        FROM resumes r JOIN config_versions t ON t.id=r.template_id AND t.kind='TEMPLATE'
        WHERE r.user_id=#{owner} AND r.status!='ARCHIVED'
        """;
    String VERSIONS="""
        SELECT CAST(v.id AS CHAR) id,CAST(resume_id AS CHAR) resumeId,version_no AS no,template_code templateId,
          origin source,content,DATE_FORMAT(v.created_at,'%Y-%m-%dT%H:%i:%s.%fZ') createdAt
        FROM resume_versions v JOIN resumes r ON r.id=v.resume_id AND r.user_id=v.user_id
        WHERE v.user_id=#{owner} AND resume_id=#{id} AND r.status!='ARCHIVED'
        """;
    @Select(SELECT+" ORDER BY r.updated_at DESC,r.id DESC")
    Page<Map<String,Object>> list(Page<?> p,long owner);
    @Select(SELECT+" AND r.id=#{id}")
    Map<String,Object> get(long owner,long id);
    @Select(VERSIONS+" ORDER BY version_no DESC")
    Page<Map<String,Object>> versions(Page<?> p,long owner,long id);
    @Select(VERSIONS+" AND v.id=#{vid}")
    Map<String,Object> version(long owner,long id,long vid);
    @Select(VERSIONS+" AND version_no=r.revision")
    Map<String,Object> current(long owner,long id);
}
