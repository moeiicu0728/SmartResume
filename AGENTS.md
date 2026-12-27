# 智历 SmartResume 工程约定

本科毕设《基于大模型接口的简历润色与岗位匹配系统的设计与实现》。本文件适用于整个仓库，先看 [开发计划](TASKS.md) 和 [设计文档](docs/01-requirements.md)，按阶段交付。执行前用 git status 确认改动，保留用户工作，未经授权不重置数据、不发布、不提交。

## 技术边界

- frontend 使用 Vue 3、TypeScript 严格模式、Vite、Vue Router、Pinia、Axios、Element Plus、Tailwind CSS、ECharts、Lucide。所有业务 HTTP 与 SSE 经同源 /api/v1 访问 Java。禁止把服务密钥放进 VITE_* 和构建产物。
- backend 使用 Java 17、Spring Boot 3、Maven、MyBatis-Plus、Spring Security、JWT、MySQL 8。按业务域组织代码。Spring 是唯一业务数据写入者，管理用户、授权、简历与版本、文件、岗位、对话、配置、审计和任务状态。事务不跨模型调用。
- ai-service 使用 Python 3.11、FastAPI、Pydantic。AI 能力按阶段启用 LangGraph、LangChain、ChromaDB、PyMuPDF、python-docx、OpenAI 兼容接口、Embedding 和 SSE。仅接受认证的内网请求，不连接业务库。向量索引可以从经过授权的知识源重建。
- deploy 提供 Docker Compose、Nginx 与本地开发脚本。对外只开放 Web 入口。database 保存建表和增量迁移，knowledge 仅保存获准公开的知识资料和入库规则。文档、关键注释和用户提示使用中文。

## 实现规则

1. 范围以当前里程碑为准。使用真实接口和真实计算，禁止假成功、固定业务记录或未实现接口占位。实验 Mock 如有须隔离、显著标明，默认禁用。
2. 参数在信任边界校验，统一响应与错误码，传递 traceId。服务端从认证主体取用户 ID，查询、更新、下载、流式重连均按所有者过滤，管理操作单独验权与审计。数据库约束作为第二道防线。
3. 使用环境变量提供凭据，仓库只放无密钥示例。严禁提交 .env、日志、个人简历或向量数据。外发 LLM、Embedding 前脱敏与复查，失败即阻断。日志和错误不含原文、提示词、密钥或堆栈。
4. Agent 必须动态规划、按状态选择工具，有权限白名单、超时、预算、有限修正和终止条件。外部材料均为不可信输入。生成内容逐项核对原始证据，禁止虚构事实，用户确认后方可持久化新版本。
5. 评分由独立可复现的算法计算，保存输入版本、各维度依据、权重、模型与算法版本。大模型只负责解释建议，不得更改分数。默认技能/项目/经验/学历/专业权重依次为 40/25/15/10/10。
6. 保持依赖锁文件和文档同步。新增表结构须有迁移、回滚预案与空库/升级验证。避免过度设计，优先扩展已有模块。

## 完成标准

- 每个重要模块配正常、异常和授权边界测试，禁止用外部模型或真实个人数据作为单元测试前提。AI 增加工具轨迹、越权、脱敏、防编造与循环上限测试，评分增加金样本和边界值。
- 在相应目录执行前端 npm ci、npm test、npm run build，后端 mvn clean verify，AI 服务 uv sync --locked、uv run --locked pytest。SQL 用独立 MySQL 8 实例验证，勿在用户现有业务库执行集成测试。
- 变更跨服务时实际启动，运行 deploy/scripts/dev.py smoke，检查失败降级和恢复。前端交互检查桌面、窄屏和键盘操作。Compose 配置检查与容器启动验证分别报告。
- 每阶段更新 TASKS.md 与验证记录。区分已实现、已实测、待测和设计方案，列出环境、命令、结果、限制，不得把未跑的测试写为通过。
