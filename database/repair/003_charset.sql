-- 仅用于旧版 V3 导入时出现乱码的库，先备份。保留用户选择的非默认分类。
SET NAMES utf8mb4;
SET @old_default = (SELECT COLUMN_DEFAULT FROM information_schema.COLUMNS
    WHERE TABLE_SCHEMA = DATABASE() AND TABLE_NAME = 'knowledge_documents' AND COLUMN_NAME = 'category');
SET @broken = CONVERT(CONVERT(CAST('简历写作规范' AS BINARY) USING latin1) USING utf8mb4);
UPDATE knowledge_documents SET category='简历写作规范'
    WHERE BINARY @old_default=BINARY @broken AND BINARY category=BINARY @broken;
UPDATE schema_versions SET description='知识源、分块配置和索引发布标识' WHERE version=3;
ALTER TABLE knowledge_documents ALTER COLUMN category SET DEFAULT '简历写作规范';
