-- SmartResume 基线 V1，仅在专用空库执行。由部署者选择数据库，脚本不删除数据。
SET NAMES utf8mb4;
SET time_zone = '+00:00';

CREATE TABLE schema_versions (
    version INT UNSIGNED PRIMARY KEY,
    description VARCHAR(120) NOT NULL,
    installed_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL COMMENT '单向口令哈希',
    display_name VARCHAR(64) NOT NULL,
    avatar_key VARCHAR(255),
    role VARCHAR(16) NOT NULL DEFAULT 'USER',
    status VARCHAR(16) NOT NULL DEFAULT 'ACTIVE',
    token_version INT UNSIGNED NOT NULL DEFAULT 0,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_users_email (email),
    KEY idx_users_status (status, created_at),
    CHECK (role IN ('USER','ADMIN')),
    CHECK (status IN ('ACTIVE','DISABLED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE user_preferences (
    user_id BIGINT UNSIGNED PRIMARY KEY,
    targets JSON NOT NULL COMMENT '城市、目标岗位、求职方向',
    writing_style VARCHAR(64),
    memory_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    external_ai_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    FOREIGN KEY (user_id) REFERENCES users(id),
    CHECK (memory_enabled IN (0,1) AND external_ai_enabled IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE resume_templates (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    code VARCHAR(64) NOT NULL,
    version INT UNSIGNED NOT NULL,
    name VARCHAR(80) NOT NULL,
    layout JSON NOT NULL COMMENT '仅允许预定义版块和样式属性',
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_template (code, version),
    CHECK (version > 0 AND enabled IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE resumes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(128) NOT NULL,
    template_id BIGINT UNSIGNED,
    revision INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '当前版本号，0 表示未产生正文',
    status VARCHAR(16) NOT NULL DEFAULT 'DRAFT',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_resume_owner (id, user_id),
    KEY idx_resume_list (user_id, status, updated_at),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (template_id) REFERENCES resume_templates(id),
    CHECK (status IN ('DRAFT','PARSING','READY','FAILED','ARCHIVED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE resume_versions (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    resume_id BIGINT UNSIGNED NOT NULL,
    version_no INT UNSIGNED NOT NULL,
    source VARCHAR(16) NOT NULL,
    content JSON NOT NULL COMMENT '用户确认的结构化快照，敏感字段由业务层保护',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_version_no (resume_id, version_no),
    UNIQUE KEY uk_version_owner (id, user_id),
    UNIQUE KEY uk_version_resume (id, resume_id, user_id),
    FOREIGN KEY (resume_id, user_id) REFERENCES resumes(id, user_id),
    CHECK (version_no > 0),
    CHECK (source IN ('PARSE','EDIT','POLISH','RESTORE'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE resume_files (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    resume_id BIGINT UNSIGNED NOT NULL,
    version_id BIGINT UNSIGNED,
    template_id BIGINT UNSIGNED,
    kind VARCHAR(12) NOT NULL,
    format VARCHAR(8) NOT NULL,
    storage_key VARCHAR(255) NOT NULL,
    size_bytes INT UNSIGNED NOT NULL,
    sha256 CHAR(64) CHARACTER SET ascii NOT NULL,
    expires_at DATETIME(3),
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_storage (storage_key),
    KEY idx_file_expire (expires_at),
    FOREIGN KEY (resume_id, user_id) REFERENCES resumes(id, user_id),
    FOREIGN KEY (version_id, resume_id, user_id) REFERENCES resume_versions(id, resume_id, user_id),
    FOREIGN KEY (template_id) REFERENCES resume_templates(id),
    CHECK (size_bytes BETWEEN 1 AND 10485760),
    CHECK ((kind='SOURCE' AND format IN ('PDF','DOCX')) OR
           (kind='EXPORT' AND format='PDF' AND version_id IS NOT NULL AND template_id IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE skills (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    canonical_name VARCHAR(80) NOT NULL,
    category VARCHAR(64) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_canonical_name (canonical_name),
    CHECK (enabled IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE skill_aliases (
    alias_norm VARCHAR(100) PRIMARY KEY COMMENT '包含规范名本身，由 Java 统一归一化',
    skill_id BIGINT UNSIGNED NOT NULL,
    FOREIGN KEY (skill_id) REFERENCES skills(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE jobs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    owner_id BIGINT UNSIGNED COMMENT '公开岗位为空，私人 JD 必填',
    visibility VARCHAR(12) NOT NULL,
    title VARCHAR(128) NOT NULL,
    company VARCHAR(128),
    city VARCHAR(64),
    description TEXT NOT NULL,
    experience_months SMALLINT UNSIGNED,
    education VARCHAR(32),
    majors JSON,
    status VARCHAR(16) NOT NULL DEFAULT 'DRAFT',
    revision INT UNSIGNED NOT NULL DEFAULT 1,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    KEY idx_job_public (visibility, status, city, updated_at),
    KEY idx_job_owner (owner_id, status, updated_at),
    FOREIGN KEY (owner_id) REFERENCES users(id),
    CHECK ((visibility='PUBLIC' AND owner_id IS NULL) OR (visibility='PRIVATE' AND owner_id IS NOT NULL)),
    CHECK (status IN ('DRAFT','PUBLISHED','ARCHIVED')),
    CHECK (revision > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE job_skills (
    job_id BIGINT UNSIGNED NOT NULL,
    skill_id BIGINT UNSIGNED NOT NULL,
    required_skill BOOLEAN NOT NULL DEFAULT TRUE,
    PRIMARY KEY (job_id, skill_id),
    FOREIGN KEY (job_id) REFERENCES jobs(id),
    FOREIGN KEY (skill_id) REFERENCES skills(id),
    CHECK (required_skill IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE matching_policies (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    version INT UNSIGNED NOT NULL,
    skill_weight DECIMAL(5,2) NOT NULL,
    project_weight DECIMAL(5,2) NOT NULL,
    experience_weight DECIMAL(5,2) NOT NULL,
    education_weight DECIMAL(5,2) NOT NULL,
    major_weight DECIMAL(5,2) NOT NULL,
    active BOOLEAN NOT NULL DEFAULT FALSE,
    active_slot TINYINT GENERATED ALWAYS AS (IF(active,1,NULL)) STORED,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_policy_version (version),
    UNIQUE KEY uk_policy_active (active_slot),
    CHECK (version > 0 AND active IN (0,1)),
    CHECK (LEAST(skill_weight,project_weight,experience_weight,education_weight,major_weight) >= 0),
    CHECK (skill_weight + project_weight + experience_weight + education_weight + major_weight = 100)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE knowledge_documents (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    source_uri VARCHAR(512) NOT NULL,
    license_note VARCHAR(255) NOT NULL,
    storage_key VARCHAR(255) NOT NULL,
    content_hash CHAR(64) CHARACTER SET ascii NOT NULL,
    revision INT UNSIGNED NOT NULL DEFAULT 1,
    index_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    embedding_model VARCHAR(128),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_doc_hash (content_hash),
    KEY idx_doc_status (index_status, updated_at),
    CHECK (index_status IN ('PENDING','INDEXING','READY','FAILED','DISABLED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE knowledge_chunks (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    document_id BIGINT UNSIGNED NOT NULL,
    revision INT UNSIGNED NOT NULL,
    ordinal_no INT UNSIGNED NOT NULL,
    locator VARCHAR(128) NOT NULL COMMENT '页码或段落范围',
    vector_key VARCHAR(128) NOT NULL,
    UNIQUE KEY uk_chunk (document_id, revision, ordinal_no),
    UNIQUE KEY uk_vector (vector_key),
    FOREIGN KEY (document_id) REFERENCES knowledge_documents(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE model_configs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    purpose VARCHAR(16) NOT NULL,
    provider_ref VARCHAR(64) NOT NULL COMMENT '映射到 Python 部署白名单，禁止存储密钥',
    model_name VARCHAR(128) NOT NULL,
    parameters JSON NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_model (provider_ref, model_name, purpose),
    CHECK (purpose IN ('CHAT','EMBEDDING') AND enabled IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE prompt_versions (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    scenario VARCHAR(64) NOT NULL,
    version INT UNSIGNED NOT NULL,
    body TEXT NOT NULL,
    active BOOLEAN NOT NULL DEFAULT FALSE,
    active_scenario VARCHAR(64) GENERATED ALWAYS AS (IF(active,scenario,NULL)) STORED,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_prompt (scenario, version),
    UNIQUE KEY uk_active_prompt (active_scenario),
    CHECK (version > 0 AND active IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE conversations (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(128) NOT NULL,
    summary TEXT COMMENT '脱敏的上下文摘要',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_chat_owner (id, user_id),
    KEY idx_chat_list (user_id, updated_at),
    FOREIGN KEY (user_id) REFERENCES users(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE agent_runs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    conversation_id BIGINT UNSIGNED,
    version_id BIGINT UNSIGNED,
    job_id BIGINT UNSIGNED,
    request_key VARCHAR(64) CHARACTER SET ascii COLLATE ascii_bin NOT NULL,
    request_hash CHAR(64) CHARACTER SET ascii NOT NULL,
    trace_id CHAR(36) CHARACTER SET ascii NOT NULL,
    task_type VARCHAR(24) NOT NULL,
    status VARCHAR(24) NOT NULL DEFAULT 'QUEUED',
    input_snapshot JSON NOT NULL COMMENT '授权资源引用、版本及算法配置，不存明文凭据',
    result_json JSON COMMENT '结构化候选结果，按所有者隔离',
    error_code VARCHAR(48),
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    finished_at DATETIME(3),
    UNIQUE KEY uk_run_request (user_id, request_key),
    UNIQUE KEY uk_run_owner (id, user_id),
    UNIQUE KEY uk_run_chat (id, conversation_id, user_id),
    KEY idx_run_user (user_id, created_at),
    KEY idx_run_status (status, updated_at),
    KEY idx_run_trace (trace_id),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (conversation_id, user_id) REFERENCES conversations(id, user_id),
    FOREIGN KEY (version_id, user_id) REFERENCES resume_versions(id, user_id),
    FOREIGN KEY (job_id) REFERENCES jobs(id),
    CHECK (status IN ('QUEUED','RUNNING','WAITING_INPUT','SUCCEEDED','FAILED','CANCELLED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE chat_messages (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    conversation_id BIGINT UNSIGNED NOT NULL,
    run_id BIGINT UNSIGNED,
    sender VARCHAR(16) NOT NULL,
    body TEXT NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_message_page (conversation_id, id),
    FOREIGN KEY (conversation_id, user_id) REFERENCES conversations(id, user_id),
    FOREIGN KEY (run_id, conversation_id, user_id) REFERENCES agent_runs(id, conversation_id, user_id),
    CHECK (sender IN ('USER','ASSISTANT'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE agent_steps (
    run_id BIGINT UNSIGNED NOT NULL,
    seq INT UNSIGNED NOT NULL,
    event_type VARCHAR(32) NOT NULL,
    tool_name VARCHAR(64),
    summary JSON NOT NULL COMMENT '用于 SSE 恢复的安全摘要，禁止原始模型输入和内部推理',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY (run_id, seq),
    FOREIGN KEY (run_id) REFERENCES agent_runs(id),
    CHECK (seq > 0)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE analysis_reports (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    run_id BIGINT UNSIGNED NOT NULL,
    report_type VARCHAR(24) NOT NULL,
    policy_id BIGINT UNSIGNED,
    job_snapshot JSON,
    total_score DECIMAL(5,2),
    details JSON NOT NULL COMMENT '维度、证据、算法和词典版本、建议',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_run_report (run_id, report_type),
    KEY idx_history (user_id, report_type, created_at),
    FOREIGN KEY (run_id, user_id) REFERENCES agent_runs(id, user_id),
    FOREIGN KEY (policy_id) REFERENCES matching_policies(id),
    CHECK (report_type IN ('DIAGNOSIS','MATCH','GAP','RECOMMENDATION')),
    CHECK (total_score IS NULL OR total_score BETWEEN 0 AND 100),
    CHECK (report_type <> 'MATCH' OR (policy_id IS NOT NULL AND total_score IS NOT NULL AND job_snapshot IS NOT NULL))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE ai_call_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    run_id BIGINT UNSIGNED,
    trace_id CHAR(36) CHARACTER SET ascii NOT NULL,
    model_config_id BIGINT UNSIGNED,
    prompt_id BIGINT UNSIGNED,
    operation VARCHAR(64) NOT NULL,
    input_tokens INT UNSIGNED,
    output_tokens INT UNSIGNED,
    duration_ms INT UNSIGNED NOT NULL,
    result_code VARCHAR(48) NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_call_time (created_at, result_code),
    KEY idx_call_trace (trace_id),
    FOREIGN KEY (run_id) REFERENCES agent_runs(id) ON DELETE SET NULL,
    FOREIGN KEY (model_config_id) REFERENCES model_configs(id),
    FOREIGN KEY (prompt_id) REFERENCES prompt_versions(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE admin_audit_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    actor_id BIGINT UNSIGNED,
    action VARCHAR(64) NOT NULL,
    target_type VARCHAR(48) NOT NULL,
    target_id VARCHAR(64) NOT NULL,
    trace_id CHAR(36) CHARACTER SET ascii NOT NULL,
    result_code VARCHAR(48) NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_audit_actor (actor_id, created_at),
    KEY idx_audit_target (target_type, target_id, created_at),
    FOREIGN KEY (actor_id) REFERENCES users(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

-- 仅引导评分配置；无演示用户、默认管理员、岗位或虚构报告。
START TRANSACTION;
INSERT INTO matching_policies
    (version, skill_weight, project_weight, experience_weight, education_weight, major_weight, active)
    VALUES (1, 40, 25, 15, 10, 10, TRUE);
INSERT INTO schema_versions (version, description) VALUES (1, 'SmartResume 初始结构');
COMMIT;
