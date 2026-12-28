SET NAMES utf8mb4;
CREATE TABLE user_chat_models (
    user_id BIGINT UNSIGNED PRIMARY KEY,
    provider VARCHAR(24) NOT NULL,
    model_name VARCHAR(128) NOT NULL,
    encrypted_key VARBINARY(1024) NOT NULL,
    updated_at DATETIME(3) NOT NULL DEFAULT CURRENT_TIMESTAMP(3) ON UPDATE CURRENT_TIMESTAMP(3),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
INSERT INTO schema_versions(version,description) VALUES(4,'个人聊天模型配置与密钥密文');
