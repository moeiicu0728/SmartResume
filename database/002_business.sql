-- 从 V1 升级。MySQL DDL 分步提交，执行前备份，最后写入版本标记。
SET NAMES utf8mb4;
CREATE TABLE job_favorites (
    user_id BIGINT UNSIGNED NOT NULL,
    job_id BIGINT UNSIGNED NOT NULL,
    created_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
    PRIMARY KEY(user_id,job_id),
    FOREIGN KEY(user_id) REFERENCES users(id),
    FOREIGN KEY(job_id) REFERENCES jobs(id)
) ENGINE=InnoDB;
CREATE TABLE primary_resumes (
    user_id BIGINT UNSIGNED PRIMARY KEY,
    resume_id BIGINT UNSIGNED NOT NULL,
    FOREIGN KEY(resume_id,user_id) REFERENCES resumes(id,user_id)
) ENGINE=InnoDB;
CREATE TABLE private_files (
    storage_key CHAR(36) CHARACTER SET ascii PRIMARY KEY,
    user_id BIGINT UNSIGNED NOT NULL,
    payload MEDIUMBLOB NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(id),
    CHECK(OCTET_LENGTH(payload) BETWEEN 1 AND 10485760)
) ENGINE=InnoDB;
ALTER TABLE jobs ADD salary VARCHAR(48), ADD industry VARCHAR(64), ADD scale VARCHAR(48),
    ADD demo_key VARCHAR(48) UNIQUE, MODIFY description MEDIUMTEXT NOT NULL;
ALTER TABLE resume_versions ADD template_code VARCHAR(64) NOT NULL DEFAULT 'classic',
    ADD origin VARCHAR(16) NOT NULL DEFAULT 'EDIT';
START TRANSACTION;
INSERT INTO resume_templates(code,version,name,layout,enabled) VALUES
 ('classic',1,'经典求职',JSON_OBJECT('color','#4F46E5','description','简洁分栏，适合技术与产品岗位'),1),
 ('minimal',1,'极简留白',JSON_OBJECT('color','#0f766e','description','清爽单栏，重点突出项目内容'),1),
 ('modern',1,'现代商务',JSON_OBJECT('color','#285092','description','深色页眉，适合职场与管理岗位'),1);
INSERT INTO schema_versions VALUES(2,'账户、简历文件与岗位收藏',CURRENT_TIMESTAMP(3));
COMMIT;
