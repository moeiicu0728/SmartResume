-- 只在新建的隔离 V4 验收库中执行
SET NAMES utf8mb4;
INSERT INTO users(email,display_name,password_hash) VALUES('upgrade@example.invalid','验收',UUID());
INSERT INTO user_chat_models(user_id,provider,model_name,encrypted_key) VALUES(1,'DEEPSEEK','test',X'01020304');
INSERT INTO user_preferences(user_id,targets,memory_enabled) VALUES(1,'{"roles":["开发"],"cities":[]}',1);
INSERT INTO resumes(user_id,title,template_id,revision) VALUES(1,'测试',1,1);
INSERT INTO primary_resumes VALUES(1,1);
INSERT INTO resume_versions(user_id,resume_id,version_no,source,content) VALUES(1,1,1,'EDIT','{}');
INSERT INTO private_files VALUES('src',1,'test'),('doc',1,'test2');
INSERT INTO resume_files(user_id,resume_id,kind,format,storage_key,size_bytes,sha256)
VALUES(1,1,'SOURCE','PDF','src',4,SHA2('test',256));
INSERT INTO knowledge_documents(title,source_uri,license_note,storage_key,content_hash)
VALUES('合成条目','test:fixed','验收','doc',SHA2('test2',256));
INSERT INTO knowledge_chunks(document_id,revision,ordinal_no,locator,vector_key) VALUES(1,1,1,'p1','test-1');
INSERT INTO skills(canonical_name,category) VALUES('Java','开发');
INSERT INTO skill_aliases VALUES('java',1),('jdk',1);
INSERT INTO jobs(visibility,title,description,status) VALUES('PUBLIC','开发','测试','PUBLISHED');
INSERT INTO job_skills VALUES(1,1,1);
INSERT INTO job_favorites(user_id,job_id) VALUES(1,1);
INSERT INTO conversations(user_id,title) VALUES(1,'测试');
INSERT INTO agent_runs(user_id,conversation_id,version_id,job_id,request_key,request_hash,trace_id,task_type,status,input_snapshot)
VALUES(1,1,1,1,UUID(),REPEAT('a',64),UUID(),'CHAT','SUCCEEDED','{}'),
      (1,NULL,1,1,UUID(),REPEAT('b',64),UUID(),'MATCH','SUCCEEDED','{}');
INSERT INTO chat_messages(user_id,conversation_id,run_id,sender,body) VALUES(1,1,1,'USER','问题'),(1,1,1,'ASSISTANT','回答');
INSERT INTO agent_steps(run_id,seq,event_type,summary) VALUES(1,1,'task_started','{}');
INSERT INTO analysis_reports(user_id,run_id,report_type,policy_id,job_snapshot,total_score,details)
VALUES(1,2,'MATCH',1,'{}',50,'{"total_score":50}');
INSERT INTO model_configs(purpose,provider_ref,model_name,parameters) VALUES('CHAT','ENV','LLM_MODEL','{}');
INSERT INTO prompt_versions(scenario,version,body,active) VALUES('agent',1,'测试',1);
INSERT INTO ai_call_logs(run_id,trace_id,model_config_id,prompt_id,operation,duration_ms,result_code)
VALUES(1,UUID(),1,1,'agent',5,'OK');
INSERT INTO admin_audit_logs(actor_id,action,target_type,target_id,trace_id,result_code) VALUES(1,'TEST','JOB','1',UUID(),'OK');
