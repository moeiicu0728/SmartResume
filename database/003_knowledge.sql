-- 已有 V2 执行一次。旧记录没有发布标识，重建之前不参与检索。
SET NAMES utf8mb4;
ALTER TABLE knowledge_documents
    ADD category VARCHAR(50) NOT NULL DEFAULT '简历写作规范',
    ADD file_format VARCHAR(8) NOT NULL DEFAULT 'TXT',
    ADD chunk_size INT UNSIGNED NOT NULL DEFAULT 360,
    ADD chunk_overlap INT UNSIGNED NOT NULL DEFAULT 60,
    ADD index_key CHAR(36) CHARACTER SET ascii UNIQUE,
    ADD CHECK (chunk_size BETWEEN 64 AND 480 AND chunk_overlap < chunk_size);
INSERT INTO schema_versions(version, description) VALUES(3,'知识源、分块配置和索引发布标识');
