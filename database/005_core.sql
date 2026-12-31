-- V5 空库基线。10 张业务表，2 张运维表。勿叠加执行旧版脚本。
SET NAMES utf8mb4;
SET time_zone='+00:00';

CREATE TABLE users (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(254) NOT NULL,
    password_hash VARCHAR(255) NOT NULL COMMENT '单向口令哈希',
    display_name VARCHAR(64) NOT NULL,
    avatar MEDIUMBLOB,
    targets JSON NOT NULL DEFAULT (JSON_OBJECT('roles',JSON_ARRAY(),'cities',JSON_ARRAY())),
    writing_style VARCHAR(64) NOT NULL DEFAULT '专业简洁',
    memory_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    external_ai_enabled BOOLEAN NOT NULL DEFAULT FALSE,
    provider VARCHAR(24), model_name VARCHAR(128), encrypted_key VARBINARY(1024),
    CHECK (memory_enabled IN (0,1) AND external_ai_enabled IN (0,1)),
    CHECK ((provider IS NULL)=(encrypted_key IS NULL) AND (provider IS NULL)=(model_name IS NULL)),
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

CREATE TABLE config_versions (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    kind ENUM('TEMPLATE','POLICY','PROMPT','MODEL') NOT NULL,
    code VARCHAR(200) NOT NULL,
    version INT UNSIGNED NOT NULL DEFAULT 1,
    name VARCHAR(128) NOT NULL DEFAULT '',
    payload JSON NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT FALSE,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_revision(kind,code,version),
    UNIQUE KEY uk_enabled(kind,code,(IF(enabled,1,NULL))),
    CHECK(version>0 AND enabled IN (0,1)),
    CHECK(kind!='POLICY' OR (code='match' AND JSON_TYPE(payload)='ARRAY' AND JSON_LENGTH(payload)=5
      AND LEAST(payload->>'$[0]'+0,payload->>'$[1]'+0,payload->>'$[2]'+0,payload->>'$[3]'+0,payload->>'$[4]'+0)>=0
      AND ROUND(payload->>'$[0]'+payload->>'$[1]'+payload->>'$[2]'+payload->>'$[3]'+payload->>'$[4]',4)=100))
) ENGINE=InnoDB;

CREATE TABLE resumes (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    title VARCHAR(128) NOT NULL,
    template_id BIGINT UNSIGNED,
    primary_flag TINYINT,
    source_format ENUM('PDF','DOCX'), source_file MEDIUMBLOB, sha256 CHAR(64) CHARACTER SET ascii,
    UNIQUE KEY uk_primary(user_id,primary_flag),
    CHECK(primary_flag IS NULL OR primary_flag=1),
    CHECK((source_format IS NULL)=(source_file IS NULL) AND (source_file IS NULL)=(sha256 IS NULL)),
    CHECK(OCTET_LENGTH(source_file) BETWEEN 1 AND 10485760),
    revision INT UNSIGNED NOT NULL DEFAULT 0 COMMENT '当前版本号，0 表示未产生正文',
    status VARCHAR(16) NOT NULL DEFAULT 'DRAFT',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_resume_owner (id, user_id),
    KEY idx_resume_list (user_id, status, updated_at),
    FOREIGN KEY (user_id) REFERENCES users(id),
    FOREIGN KEY (template_id) REFERENCES config_versions(id),
    CHECK (status IN ('DRAFT','PARSING','READY','FAILED','ARCHIVED'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE resume_versions (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    resume_id BIGINT UNSIGNED NOT NULL,
    version_no INT UNSIGNED NOT NULL,
    source VARCHAR(16) NOT NULL,
    template_code VARCHAR(64) NOT NULL DEFAULT 'classic',
    origin VARCHAR(16) NOT NULL DEFAULT 'EDIT',
    content JSON NOT NULL COMMENT '用户确认的结构化快照，敏感字段由业务层保护',
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_version_no (resume_id, version_no),
    UNIQUE KEY uk_version_owner (id, user_id),
    UNIQUE KEY uk_version_resume (id, resume_id, user_id),
    FOREIGN KEY (resume_id, user_id) REFERENCES resumes(id, user_id),
    CHECK (version_no > 0),
    CHECK (source IN ('PARSE','EDIT','POLISH','RESTORE'))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE skills (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    canonical_name VARCHAR(80) NOT NULL,
    category VARCHAR(64) NOT NULL,
    enabled BOOLEAN NOT NULL DEFAULT TRUE,
    aliases JSON NOT NULL,
    UNIQUE KEY uk_alias ((CAST(aliases AS CHAR(100) ARRAY))),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_canonical_name (canonical_name),
    CHECK (enabled IN (0,1))
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE jobs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    owner_id BIGINT UNSIGNED COMMENT '公开岗位为空，私人 JD 必填',
    visibility VARCHAR(12) NOT NULL,
    title VARCHAR(128) NOT NULL,
    company VARCHAR(128),
    city VARCHAR(64),
    description MEDIUMTEXT NOT NULL,
    experience_months SMALLINT UNSIGNED,
    education VARCHAR(32),
    majors JSON,
    salary VARCHAR(48), industry VARCHAR(64), scale VARCHAR(48), demo_key VARCHAR(48) UNIQUE,
    required_ids JSON NOT NULL DEFAULT (JSON_ARRAY()), bonus_ids JSON NOT NULL DEFAULT (JSON_ARRAY()),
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

CREATE TABLE job_tracker (
    user_id BIGINT UNSIGNED NOT NULL,
    job_id BIGINT UNSIGNED NOT NULL,
    favorite BOOLEAN NOT NULL DEFAULT TRUE,
    stage ENUM('SAVED','CONTACTED','APPLIED','REPLIED','INTERVIEW','CLOSED'),
    source_url VARCHAR(255),
    note VARCHAR(500),
    version_id BIGINT UNSIGNED,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    PRIMARY KEY(user_id,job_id),
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(job_id) REFERENCES jobs(id),
    FOREIGN KEY(version_id,user_id) REFERENCES resume_versions(id,user_id),
    CHECK(favorite IN (0,1))
) ENGINE=InnoDB;

CREATE TABLE knowledge_documents (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(200) NOT NULL,
    source_uri VARCHAR(512) NOT NULL,
    license_note VARCHAR(255) NOT NULL,
    payload MEDIUMBLOB NOT NULL,
    chunks JSON NOT NULL DEFAULT (JSON_ARRAY()),
    category VARCHAR(50) NOT NULL DEFAULT '简历写作规范',
    file_format VARCHAR(8) NOT NULL DEFAULT 'TXT',
    chunk_size INT UNSIGNED NOT NULL DEFAULT 360,
    chunk_overlap INT UNSIGNED NOT NULL DEFAULT 60,
    index_key CHAR(36) CHARACTER SET ascii UNIQUE,
    CHECK (chunk_size BETWEEN 64 AND 480 AND chunk_overlap < chunk_size),
    content_hash CHAR(64) CHARACTER SET ascii NOT NULL,
    revision INT UNSIGNED NOT NULL DEFAULT 1,
    index_status VARCHAR(16) NOT NULL DEFAULT 'PENDING',
    embedding_model VARCHAR(128),
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    UNIQUE KEY uk_doc_hash (content_hash),
    KEY idx_doc_status (index_status, updated_at),
    CHECK (index_status IN ('PENDING','INDEXING','READY','FAILED','DISABLED'))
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
    question TEXT, answer TEXT,
    events JSON NOT NULL DEFAULT (JSON_ARRAY()),
    report_id BIGINT UNSIGNED UNIQUE,
    job_snapshot JSON, total_score DECIMAL(5,2),
    CHECK(total_score IS NULL OR total_score BETWEEN 0 AND 100),
    CHECK(task_type!='MATCH' OR status!='SUCCEEDED' OR (total_score IS NOT NULL AND job_snapshot IS NOT NULL AND result_json IS NOT NULL)),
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

-- 运维日志与数据库版本

CREATE TABLE activity_logs (
    id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
    kind ENUM('AI','ADMIN') NOT NULL DEFAULT 'AI',
    actor_id BIGINT UNSIGNED, target_type VARCHAR(48), target_id VARCHAR(64),
    FOREIGN KEY(actor_id) REFERENCES users(id) ON DELETE SET NULL,
    run_id BIGINT UNSIGNED,
    trace_id CHAR(36) CHARACTER SET ascii NOT NULL,
    model_config_id BIGINT UNSIGNED,
    prompt_id BIGINT UNSIGNED,
    operation VARCHAR(64) NOT NULL,
    input_tokens INT UNSIGNED,
    output_tokens INT UNSIGNED,
    duration_ms INT UNSIGNED NOT NULL DEFAULT 0,
    result_code VARCHAR(48) NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    KEY idx_call_time (created_at, result_code),
    KEY idx_call_trace (trace_id),
    FOREIGN KEY (run_id) REFERENCES agent_runs(id) ON DELETE SET NULL,
    FOREIGN KEY (model_config_id) REFERENCES config_versions(id),
    FOREIGN KEY (prompt_id) REFERENCES config_versions(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

CREATE TABLE schema_versions (
    version INT UNSIGNED PRIMARY KEY,
    description VARCHAR(120) NOT NULL,
    installed_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;

START TRANSACTION;
INSERT INTO config_versions(kind,code,version,name,payload,enabled) VALUES
 ('TEMPLATE','classic',1,'经典求职',JSON_OBJECT('color','#4F46E5','description','简洁分栏，适合技术与产品岗位'),1),
 ('TEMPLATE','minimal',1,'极简留白',JSON_OBJECT('color','#0f766e','description','清爽单栏，重点突出项目内容'),1),
 ('TEMPLATE','modern',1,'现代商务',JSON_OBJECT('color','#285092','description','深色页眉，适合职场与管理岗位'),1);
INSERT INTO config_versions(kind,code,payload,enabled) VALUES('POLICY','match',JSON_ARRAY(40,25,15,10,10),1);
INSERT INTO schema_versions(version,description) VALUES(5,'精简版与岗位跟进');
COMMIT;
