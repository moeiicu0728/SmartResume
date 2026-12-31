-- 由 deploy/scripts/upgrade_core.py 填入源库名并拼接新库结构。停写后用 mysql 批处理执行，禁止 --force。
START TRANSACTION WITH CONSISTENT SNAPSHOT;
INSERT INTO schema_versions(version,description) VALUES(5,'从 V4 副本迁入');
-- 对不符合应用约束的数据中止迁移，禁止静默丢失旧数据。重复主键让批处理失败并回滚。
INSERT INTO schema_versions(version,description)
SELECT 5,'请核对旧库版本、文件、任务及消息' WHERE
  COALESCE((SELECT MAX(version) FROM V4_SOURCE.schema_versions),0)<>4
  OR EXISTS(SELECT 1 FROM V4_SOURCE.chat_messages WHERE run_id IS NULL)
  OR EXISTS(SELECT 1 FROM V4_SOURCE.chat_messages GROUP BY run_id,sender HAVING COUNT(*)>1)
  OR EXISTS(SELECT 1 FROM V4_SOURCE.agent_runs WHERE status='RUNNING')
  OR EXISTS(SELECT 1 FROM V4_SOURCE.analysis_reports WHERE report_type<>'MATCH' OR id>run_id)
  OR EXISTS(SELECT 1 FROM V4_SOURCE.resume_files WHERE kind<>'SOURCE')
  OR EXISTS(SELECT 1 FROM V4_SOURCE.resume_files f LEFT JOIN V4_SOURCE.private_files b
      ON b.storage_key=f.storage_key AND b.user_id=f.user_id WHERE b.payload IS NULL OR SHA2(b.payload,256)<>f.sha256)
  OR EXISTS(SELECT 1 FROM V4_SOURCE.users u LEFT JOIN V4_SOURCE.private_files b
      ON b.storage_key=u.avatar_key AND b.user_id=u.id WHERE u.avatar_key IS NOT NULL AND b.payload IS NULL);

INSERT INTO users(id,email,password_hash,display_name,role,status,token_version,created_at,updated_at,avatar,
    targets,writing_style,memory_enabled,external_ai_enabled,provider,model_name,encrypted_key)
SELECT u.id,u.email,u.password_hash,u.display_name,u.role,u.status,u.token_version,u.created_at,u.updated_at,b.payload,
    COALESCE(p.targets,JSON_OBJECT('roles',JSON_ARRAY(),'cities',JSON_ARRAY())),COALESCE(p.writing_style,'专业简洁'),
    COALESCE(p.memory_enabled,0),COALESCE(p.external_ai_enabled,0),m.provider,m.model_name,m.encrypted_key
FROM V4_SOURCE.users u LEFT JOIN V4_SOURCE.user_preferences p ON u.id=p.user_id
LEFT JOIN V4_SOURCE.user_chat_models m ON u.id=m.user_id
LEFT JOIN V4_SOURCE.private_files b ON b.storage_key=u.avatar_key AND b.user_id=u.id;

INSERT INTO config_versions(id,kind,code,version,name,payload,enabled,created_at)
SELECT id,'TEMPLATE',code,version,name,layout,enabled,created_at FROM V4_SOURCE.resume_templates;
INSERT INTO config_versions(kind,code,version,payload,enabled,created_at)
SELECT 'POLICY','match',version,JSON_ARRAY(skill_weight,project_weight,experience_weight,education_weight,major_weight),
    active,created_at FROM V4_SOURCE.matching_policies;
INSERT INTO config_versions(kind,code,version,payload,enabled,created_at)
SELECT 'PROMPT',scenario,version,JSON_OBJECT('body',body),active,created_at FROM V4_SOURCE.prompt_versions;
INSERT INTO config_versions(kind,code,name,payload,enabled,created_at)
SELECT 'MODEL',CONCAT_WS(':',provider_ref,purpose,model_name),model_name,parameters,enabled,updated_at FROM V4_SOURCE.model_configs;

INSERT INTO resumes(id,user_id,title,template_id,revision,status,created_at,updated_at,primary_flag,source_format,source_file,sha256)
SELECT r.id,r.user_id,r.title,r.template_id,r.revision,r.status,r.created_at,r.updated_at,IF(p.resume_id IS NULL,NULL,1),
       f.format,b.payload,f.sha256
FROM V4_SOURCE.resumes r LEFT JOIN V4_SOURCE.primary_resumes p ON p.resume_id=r.id AND p.user_id=r.user_id
LEFT JOIN V4_SOURCE.resume_files f ON f.resume_id=r.id AND f.user_id=r.user_id
LEFT JOIN V4_SOURCE.private_files b ON b.storage_key=f.storage_key AND b.user_id=f.user_id;
INSERT INTO resume_versions(id,user_id,resume_id,version_no,source,template_code,origin,content,created_at)
SELECT id,user_id,resume_id,version_no,source,template_code,origin,content,created_at FROM V4_SOURCE.resume_versions;
INSERT INTO skills(id,canonical_name,category,enabled,updated_at,aliases)
SELECT s.id,s.canonical_name,s.category,s.enabled,s.updated_at,
    (SELECT JSON_ARRAYAGG(alias_norm) FROM V4_SOURCE.skill_aliases WHERE skill_id=s.id) FROM V4_SOURCE.skills s;
INSERT INTO jobs(id,owner_id,visibility,title,company,city,description,experience_months,education,majors,status,
    revision,created_at,updated_at,salary,industry,scale,demo_key,required_ids,bonus_ids)
SELECT j.id,owner_id,visibility,title,company,city,description,experience_months,education,majors,status,
    revision,created_at,updated_at,salary,industry,scale,demo_key,
    COALESCE((SELECT JSON_ARRAYAGG(skill_id) FROM V4_SOURCE.job_skills WHERE job_id=j.id AND required_skill),JSON_ARRAY()),
    COALESCE((SELECT JSON_ARRAYAGG(skill_id) FROM V4_SOURCE.job_skills WHERE job_id=j.id AND NOT required_skill),JSON_ARRAY())
FROM V4_SOURCE.jobs j;
INSERT INTO job_tracker(user_id,job_id,created_at,updated_at)
SELECT user_id,job_id,created_at,created_at FROM V4_SOURCE.job_favorites;

INSERT INTO knowledge_documents(id,title,source_uri,license_note,payload,chunks,category,file_format,chunk_size,
    chunk_overlap,index_key,content_hash,revision,index_status,embedding_model,updated_at)
SELECT d.id,title,source_uri,license_note,(SELECT payload FROM V4_SOURCE.private_files WHERE storage_key=d.storage_key),
    COALESCE((SELECT JSON_ARRAYAGG(JSON_OBJECT('locator',locator,'vectorKey',vector_key)) FROM V4_SOURCE.knowledge_chunks
        WHERE document_id=d.id AND revision=d.revision),JSON_ARRAY()),
    category,file_format,chunk_size,chunk_overlap,index_key,content_hash,revision,index_status,embedding_model,updated_at
FROM V4_SOURCE.knowledge_documents d;
INSERT INTO conversations(id,user_id,title,summary,created_at,updated_at)
SELECT id,user_id,title,summary,created_at,updated_at FROM V4_SOURCE.conversations;
INSERT INTO agent_runs(id,user_id,conversation_id,version_id,job_id,request_key,request_hash,trace_id,task_type,status,
    input_snapshot,result_json,error_code,created_at,updated_at,finished_at,report_id,job_snapshot,total_score,question,answer,events)
SELECT a.id,a.user_id,a.conversation_id,a.version_id,a.job_id,a.request_key,a.request_hash,a.trace_id,a.task_type,a.status,
    a.input_snapshot,COALESCE(p.details,a.result_json),a.error_code,a.created_at,a.updated_at,a.finished_at,p.id,p.job_snapshot,p.total_score,
    (SELECT body FROM V4_SOURCE.chat_messages WHERE run_id=a.id AND sender='USER'),
    (SELECT body FROM V4_SOURCE.chat_messages WHERE run_id=a.id AND sender='ASSISTANT'),
    COALESCE((SELECT JSON_ARRAYAGG(JSON_MERGE_PATCH(summary,JSON_OBJECT('seq',seq,'event',event_type,'tool',tool_name)))
      FROM V4_SOURCE.agent_steps WHERE run_id=a.id),JSON_ARRAY())
FROM V4_SOURCE.agent_runs a LEFT JOIN V4_SOURCE.analysis_reports p ON p.run_id=a.id AND a.user_id=p.user_id;
INSERT INTO activity_logs(id,run_id,trace_id,model_config_id,prompt_id,operation,input_tokens,output_tokens,duration_ms,result_code,created_at)
SELECT l.id,l.run_id,l.trace_id,cm.id,cp.id,l.operation,l.input_tokens,l.output_tokens,l.duration_ms,l.result_code,l.created_at
FROM V4_SOURCE.ai_call_logs l LEFT JOIN V4_SOURCE.model_configs m ON m.id=l.model_config_id
LEFT JOIN config_versions cm ON cm.kind='MODEL' AND cm.code=CONCAT_WS(':',m.provider_ref,m.purpose,m.model_name)
LEFT JOIN V4_SOURCE.prompt_versions p ON p.id=l.prompt_id
LEFT JOIN config_versions cp ON cp.kind='PROMPT' AND cp.code=p.scenario AND cp.version=p.version;
INSERT INTO activity_logs(kind,actor_id,operation,target_type,target_id,trace_id,result_code,created_at)
SELECT 'ADMIN',actor_id,action,target_type,target_id,trace_id,result_code,created_at FROM V4_SOURCE.admin_audit_logs;
COMMIT;
