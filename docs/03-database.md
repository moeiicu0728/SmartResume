# 03 数据库设计

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

**基线 V1**　[001_init.sql](../database/001_init.sql) 适用于专用空库 MySQL 8.0.16 及以上版本，使用 InnoDB、utf8mb4、utf8mb4_0900_ai_ci。实测版本为 8.0.39。脚本不指定、删除或重建数据库。部署程序选择目标库。数据定义与约束以 SQL 为准。

**业务迁移 V2**　空库按序执行 001 和 [002_business.sql](../database/002_business.sql)。已存在 V1 的实例仅执行 002。新增 job_favorites（用户和岗位复合主键）、primary_resumes（含所有者的复合外键）、private_files（随机存储键、用户、MEDIUMBLOB）。扩展 jobs 的薪资、行业、规模、演示去重键和描述容量，以及 resume_versions 的模板与操作来源。内置三种模板，不创建默认账号。

**当前 V3**　V2 库执行一次 [003_knowledge.sql](../database/003_knowledge.sql)，空库按序执行 001、002、003。Java 就绪探针和 Compose 检查 version=3。文档原件存放在 private_files，index_key 是每次重建生成的独立 UUID，只有 READY 且键非空的文档能参与查询。升级前如有旧文档，先核实原件可用性、格式与授权，再替换或重建。未发布数据不会被自动导入向量库。

**V3 回滚**　升级前暂停写入并备份 V2 全库和对应部署版本。若需回滚，先保留升级后新发布的原件、授权和审计记录，恢复备份至独立库，验证版本、附件与行数后切回 V2 应用。派生索引可以隔离并从已审核原件重建。已验证空库和本地 V2 升级，未演练备份恢复。

**V2 回滚预案**　升级前停止写入并备份完整 V1 库，校验备份可读。DDL 分步提交，失败不要直接重放。先保留故障现场与新增数据，恢复备份到另一空库，检查版本、行数和附件后切回兼容的 V1 服务。开发环境已实测空库和 V1 升级，备份恢复演练待完成。

## 1. 数据约定

- 服务端按 UTC 存储 DATETIME(3)，响应使用含时区的 ISO 8601。主键通常为 BIGINT UNSIGNED，Java 映射限定在正 long 范围，对外编码为十进制字符串，避免 JavaScript 精度损失。
- 个人资源由 user_id 或 owner_id 定界，前端不得指定所有者。外键防止悬空引用，复合键把数据行和所有者绑定。数据库不代替请求级鉴权。默认限制硬删除，只有调用日志的 run_id 和审计的 actor_id 在引用删除后置空。
- 高频筛选字段、引用和数值单独成列。JSON 保存迭代中的结构化快照，不直接作为权限条件。应用层校验 schemaVersion、长度、字段白名单和对象键。密码哈希与敏感资料均禁止出现在通用列表 DTO 中。
- V1 脚本只写入 schema_versions.version=1 和一条生效评分策略，无种子用户、岗位、技能、模型、知识或分析结果。schema_versions 在末尾提交，避免部分执行时错误通过初始就绪检查。

## 2. 实体关系

```mermaid
erDiagram
    users ||--o| user_preferences : preferences
    users ||--o{ resumes : owns
    resumes ||--o{ resume_versions : snapshots
    resumes ||--o{ resume_files : stores
    resume_templates o|--o{ resumes : selected
    resume_versions o|--o{ resume_files : exports
    users o|--o{ jobs : private_owner
    jobs ||--o{ job_skills : requires
    skills ||--o{ job_skills : maps
    skills ||--o{ skill_aliases : normalizes
    users ||--o{ conversations : owns
    conversations ||--o{ chat_messages : holds
    conversations o|--o{ agent_runs : invokes
    resume_versions o|--o{ agent_runs : analyzes
    jobs o|--o{ agent_runs : targets
    agent_runs ||--o{ agent_steps : emits
    agent_runs ||--o{ analysis_reports : produces
    matching_policies o|--o{ analysis_reports : weights
    knowledge_documents ||--o{ knowledge_chunks : indexes
    agent_runs o|--o{ ai_call_logs : measures
    model_configs o|--o{ ai_call_logs : selects
    prompt_versions o|--o{ ai_call_logs : prompts
    users o|--o{ admin_audit_logs : administers
```

图中省略 schema_versions 和部分用于强化所有权的重复关系。M0 仅使用基线标记做运行时查询。其余表为后续实现预建。

## 3. 表职责与索引

|表|含义与关键约束|主要查询路径|
|---|---|---|
|schema_versions|初始化与后续迁移的版本标记|主键 version|
|users|邮箱唯一，角色 USER/ADMIN；状态 ACTIVE/DISABLED，token_version 用于撤销|邮箱登录、状态和注册时间|
|user_preferences|每人至多一行，记忆、外部处理默认关闭|user_id 主键|
|resumes|逻辑简历，revision 从 0 开始，记录模板引用|所有者、状态、更新时间|
|resume_versions|不可变快照，来源 PARSE/EDIT/POLISH/RESTORE；同简历版本号唯一|简历与版本号、版本与所有者|
|resume_files|原件与导出件共表；导出必须指明版本和模板，随机 storage_key 唯一|简历、所属版本、过期清理|
|resume_templates|布局配置，每个 code 和 version 唯一；仅允许白名单属性|模板版本查询|
|skills|技能规范名唯一，按启用状态生成词典|规范名精确匹配|
|skill_aliases|归一化后别名全局唯一，规范名也登记为别名|alias_norm 主键|
|jobs|PUBLIC 无所有者，PRIVATE 必须有所有者；含经验月数、学历与专业|可见性、状态、城市和时间；所有者、状态和时间|
|job_skills|岗位与技能多对多，区分必需与加分|复合主键与反向技能索引|
|matching_policies|百分比保留两位，五项非负、合计 100；生成列保证至多一条启用|策略版本、生效槽位|
|knowledge_documents|知识来源、许可、文件标识、修订号、索引状态|内容摘要去重、状态与更新时间|
|knowledge_chunks|分块位置与向量引用，向量键唯一|文档、修订号和顺序|
|model_configs|用途 CHAT/EMBEDDING，provider_ref 引用运行环境的供应商配置|供应商、模型和用途唯一|
|prompt_versions|场景下版本唯一，生成列使同场景至多一个生效版本|场景和版本、生效场景|
|conversations|私有会话和脱敏摘要|所有者与更新时间|
|chat_messages|用户与助手消息，关联任务时必须同一会话、同一用户|会话与递增消息编号|
|agent_runs|任务、输入快照、候选结果、终态和请求摘要；每个用户的请求键唯一|用户历史、状态超时扫描、trace_id|
|agent_steps|按任务递增的进度摘要，可用于 SSE 重连|run_id 与 seq 复合主键|
|analysis_reports|诊断、匹配、差距、推荐；同任务同类型唯一，匹配必有策略和 JD 快照|用户、报告类型与时间|
|ai_call_logs|仅记录操作、耗时、用量和结果码，未返回的用量为 NULL|调用时间、结果和跟踪编号|
|admin_audit_logs|管理动作、目标和结果，不记录原始内容|操作者或被操作对象与时间|

小规模关键词搜索先按可见性和状态缩小范围再匹配标题。包含式 LIKE 不能依赖普通 B 树解决，M4 根据 EXPLAIN 与中文搜索样本评估全文索引。分页按时间和 id 稳定排序。

## 4. 事务与 JSON 契约

- **版本保存**　校验所有者与 baseRevision，执行条件更新 `WHERE id=? AND user_id=? AND revision=?`，影响行数必须为 1。同一事务插入 version_no=baseRevision+1 的快照。任一失败回滚，条件冲突返回 409。历史恢复也走这条路径。
- **任务和报告**　request_key 使用大小写敏感的 ASCII 比较。request_hash 包含规范化请求、操作类型与输入版本。相同键不同摘要返回 409。任务引用的私人岗位仅靠普通外键不能保证同一用户，Java 必须额外判断 owner_id，公开岗位须已发布。写入结果时再次校验状态和权限。成功报告、终态和最后事件同事务写入。
- **发布**　策略和提示词先锁定当前生效行，再停用旧版、插入或激活新版本，失败回滚。唯一键防止双生效；应用保证正常发布后至少一条有效。权重和词典变更不覆盖历史报告快照。
- **内容字段**　resume_versions.content 包含 schemaVersion、basics、education、experiences、projects、skills 和 evidence。项目条目有稳定条目 ID、文字和来源坐标。user_preferences.targets 包含 cities、roles。jobs.majors 是专业名称数组。
- **可重现性**　agent_runs.input_snapshot 记录授权引用、岗位修订、词典摘要及相关映射、算法版本、模型标识、提示词版本和预算。analysis_reports.details 含维度得分、权重、匹配依据、已体现与未体现技能、建议及特征输入摘要。匹配时 job_snapshot 冻结计算所用 JD。模型参数只允许温度、最大输出等批准字段。

## 5. 生命周期与迁移

1. 简历从 DRAFT 到 PARSING，再到 READY 或 FAILED。用户可重试或归档。下架岗位和停用模板保留历史引用。账号停用不自动硬删除。删除私有资源须检查依赖并展示影响，先取消关联任务，再清除文件、消息、报告、步骤、任务、版本和主记录。撤回偏好记忆后删除偏好和派生摘要。
2. 拟定默认导出件有效 24 小时，解析临时文件在结束时清理，任务摘要与调用日志保留 30 天后清除或去标识。用户保存的简历、会话与报告保留到主动删除。删除关联日志时遵循外键顺序。保留期与后台清理任务尚待实施。
3. 只在空库运行 001。Compose 初始化文件仅在新卷首次启动时执行。结构变化新增编号脚本，先备份并在隔离副本验证，再扩展列和索引、分批回填、切换读写，最后延后清理旧列。MySQL DDL 有隐式提交，不能依赖普通事务整体撤销。失败时暂停写入，按已执行语句修复或恢复演练过的备份。禁止直接清卷覆盖现有数据。
4. 新库用 [约束用例](../database/tests/constraints.sql) 验证。该脚本需要存储过程权限，业务账号不需要。测试行回滚，自增序列可能前进。升级用例还要比较行数、引用完整性、生效策略、查询计划和备份恢复结果。

## 6. 字段字典

下表与基线 SQL 同步，`?` 标记允许 NULL，`U` 表示 UNSIGNED。默认值、生成列、联合键及 CHECK 表达式见 SQL。

|表|字段与类型|
|---|---|
|schema_versions|`version` INT U、`description` VARCHAR(120)、`installed_at` DATETIME(3)|
|users|`id` BIGINT U、`email` VARCHAR(254)、`password_hash` VARCHAR(255)、`display_name` VARCHAR(64)、`avatar_key` VARCHAR(255)?、`role` VARCHAR(16)、`status` VARCHAR(16)、`token_version` INT U、`created_at` DATETIME(3)、`updated_at` DATETIME(3)|
|user_preferences|`user_id` BIGINT U、`targets` JSON、`writing_style` VARCHAR(64)?、`memory_enabled` BOOLEAN、`external_ai_enabled` BOOLEAN、`updated_at` DATETIME(3)|
|resume_templates|`id` BIGINT U、`code` VARCHAR(64)、`version` INT U、`name` VARCHAR(80)、`layout` JSON、`enabled` BOOLEAN、`created_at` DATETIME(3)|
|resumes|`id` BIGINT U、`user_id` BIGINT U、`title` VARCHAR(128)、`template_id` BIGINT U?、`revision` INT U、`status` VARCHAR(16)、`created_at` DATETIME(3)、`updated_at` DATETIME(3)|
|resume_versions|`id` BIGINT U、`user_id` BIGINT U、`resume_id` BIGINT U、`version_no` INT U、`source` VARCHAR(16)、`content` JSON、`created_at` DATETIME(3)|
|resume_files|`id` BIGINT U、`user_id` BIGINT U、`resume_id` BIGINT U、`version_id` BIGINT U?、`template_id` BIGINT U?、`kind` VARCHAR(12)、`format` VARCHAR(8)、`storage_key` VARCHAR(255)、`size_bytes` INT U、`sha256` CHAR(64)、`expires_at` DATETIME(3)?、`created_at` DATETIME(3)|
|skills|`id` BIGINT U、`canonical_name` VARCHAR(80)、`category` VARCHAR(64)、`enabled` BOOLEAN、`updated_at` DATETIME(3)|
|skill_aliases|`alias_norm` VARCHAR(100)、`skill_id` BIGINT U|
|jobs|`id` BIGINT U、`owner_id` BIGINT U?、`visibility` VARCHAR(12)、`title` VARCHAR(128)、`company` VARCHAR(128)?、`city` VARCHAR(64)?、`description` TEXT、`experience_months` SMALLINT U?、`education` VARCHAR(32)?、`majors` JSON?、`status` VARCHAR(16)、`revision` INT U、`created_at` DATETIME(3)、`updated_at` DATETIME(3)|
|job_skills|`job_id` BIGINT U、`skill_id` BIGINT U、`required_skill` BOOLEAN|
|matching_policies|`id` BIGINT U、`version` INT U、`skill_weight` DECIMAL(5,2)、`project_weight` DECIMAL(5,2)、`experience_weight` DECIMAL(5,2)、`education_weight` DECIMAL(5,2)、`major_weight` DECIMAL(5,2)、`active` BOOLEAN、`active_slot` TINYINT?、`created_at` DATETIME(3)|
|knowledge_documents|`id` BIGINT U、`title` VARCHAR(200)、`source_uri` VARCHAR(512)、`license_note` VARCHAR(255)、`storage_key` VARCHAR(255)、`content_hash` CHAR(64)、`revision` INT U、`category` VARCHAR(50)、`file_format` VARCHAR(8)、`chunk_size`、`chunk_overlap` INT U、`index_key` CHAR(36)?、`index_status` VARCHAR(16)、`embedding_model` VARCHAR(128)?、`updated_at` DATETIME(3)|
|knowledge_chunks|`id` BIGINT U、`document_id` BIGINT U、`revision` INT U、`ordinal_no` INT U、`locator` VARCHAR(128)、`vector_key` VARCHAR(128)|
|model_configs|`id` BIGINT U、`purpose` VARCHAR(16)、`provider_ref` VARCHAR(64)、`model_name` VARCHAR(128)、`parameters` JSON、`enabled` BOOLEAN、`updated_at` DATETIME(3)|
|prompt_versions|`id` BIGINT U、`scenario` VARCHAR(64)、`version` INT U、`body` TEXT、`active` BOOLEAN、`active_scenario` VARCHAR(64)?、`created_at` DATETIME(3)|
|conversations|`id` BIGINT U、`user_id` BIGINT U、`title` VARCHAR(128)、`summary` TEXT?、`created_at` DATETIME(3)、`updated_at` DATETIME(3)|
|agent_runs|`id` BIGINT U、`user_id` BIGINT U、`conversation_id` BIGINT U?、`version_id` BIGINT U?、`job_id` BIGINT U?、`request_key` VARCHAR(64)、`request_hash` CHAR(64)、`trace_id` CHAR(36)、`task_type` VARCHAR(24)、`status` VARCHAR(24)、`input_snapshot` JSON、`result_json` JSON?、`error_code` VARCHAR(48)?、`created_at` DATETIME(3)、`updated_at` DATETIME(3)、`finished_at` DATETIME(3)?|
|chat_messages|`id` BIGINT U、`user_id` BIGINT U、`conversation_id` BIGINT U、`run_id` BIGINT U?、`sender` VARCHAR(16)、`body` TEXT、`created_at` DATETIME(3)|
|agent_steps|`run_id` BIGINT U、`seq` INT U、`event_type` VARCHAR(32)、`tool_name` VARCHAR(64)?、`summary` JSON、`created_at` DATETIME(3)|
|analysis_reports|`id` BIGINT U、`user_id` BIGINT U、`run_id` BIGINT U、`report_type` VARCHAR(24)、`policy_id` BIGINT U?、`job_snapshot` JSON?、`total_score` DECIMAL(5,2)?、`details` JSON、`created_at` DATETIME(3)|
|ai_call_logs|`id` BIGINT U、`run_id` BIGINT U?、`trace_id` CHAR(36)、`model_config_id` BIGINT U?、`prompt_id` BIGINT U?、`operation` VARCHAR(64)、`input_tokens` INT U?、`output_tokens` INT U?、`duration_ms` INT U、`result_code` VARCHAR(48)、`created_at` DATETIME(3)|
|admin_audit_logs|`id` BIGINT U、`actor_id` BIGINT U?、`action` VARCHAR(64)、`target_type` VARCHAR(48)、`target_id` VARCHAR(64)、`trace_id` CHAR(36)、`result_code` VARCHAR(48)、`created_at` DATETIME(3)|
