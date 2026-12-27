# 12 求职知识库与 RAG 验证记录

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

## 1. 在开发环境复现

以 Windows PowerShell 和仓库根目录为例。先按 [README](../README.md) 初始化 .env、MySQL、Java、Python 和前端。已有 V2 库先备份再执行 local_mysql.py migrate，空库按 001、002、003 的顺序建表。使用 [demo.py](10-business.md) 显式创建本地测试账号。首次启动 AI 服务前执行以下命令。

```powershell
uv sync --directory ai-service --locked --python 3.11
python -X utf8 deploy/scripts/fetch_embedding.py
```

脚本从 [Xenova/bge-small-zh-v1.5](https://huggingface.co/Xenova/bge-small-zh-v1.5) 固定修订下载 ONNX 量化权重与分词器，逐个校验 SHA-256，保存至 .local/bge-small-zh。只需首次下载时联网。三个服务启动后执行以下命令。

```powershell
ai-service\.venv\Scripts\python.exe -X utf8 deploy/scripts/seed_knowledge.py
python -X utf8 deploy/scripts/dev.py smoke
```

脚本使用 .local/demo.env 中的本地开发管理员凭据，通过回环地址登录并调用管理接口，跳过已存在的同名同授权示例。不会替换现有内容。需要更新时在[知识库](http://127.0.0.1:5174/admin/knowledge)选择对应行的“替换文档”。用普通账号进入[智能求职助手](http://127.0.0.1:5174/assistant)，选择“知识检索”，输入“如何用 STAR 法则描述项目经历？”。首次冷启动会加载向量模型。

## 2. 配置

|Python 环境变量|默认值|约束与行为|
|---|---|---|
|CHUNK_SIZE|360|64–480 个字符|
|CHUNK_OVERLAP|60|0 至分块大小减一|
|TOP_K|4|1–10|
|SIMILARITY_THRESHOLD|0.54|0–1，保留大于或等于阈值的余弦相似度|
|CHROMA_DIR|../.local/chroma|相对 ai-service 进程目录。容器使用命名卷 /app/chroma|
|RAG_MODEL_DIR|../.local/bge-small-zh|容器只读挂载至 /app/bge|
|LLM_BASE_URL、LLM_API_KEY、LLM_MODEL|空|只用于外部聊天模型。此次按 [DeepSeek 接口](https://api-docs.deepseek.com/zh-cn/)使用 https://api.deepseek.com 与 deepseek-flash|
|EMBEDDING_BASE_URL、EMBEDDING_API_KEY、EMBEDDING_MODEL|空|可选的独立 OpenAI 兼容向量服务。配置后需要重新索引，服务端按地址和模型名区分集合|

表中为初始值，重启 AI 服务可加载新配置。管理页面可逐次显式指定分块和检索参数。未指定时使用服务默认值，重建沿用文档已有分块设置。向量维度或文本预处理发生变化时应更换集合标识并重建。生产配置须使用独立凭据，禁止将密钥写进示例、Vite 或日志。

## 3. 数据和权限边界

- Spring 校验管理员、分类、许可声明、大小和后缀。文件名作为标题，来源记为 upload 加原文件名，作者与授权记录在 licenseNote。内容 SHA-256 去重。仅可上传获准公开的资料，禁止上传真实简历、私人岗位说明或个人信息。
- 单文件上限 10 MiB。Markdown 与 TXT 使用 UTF-8，拒绝二进制头、空正文和超过十万字的资料。PDF 使用 PyMuPDF，最多 40 页，每页最多 12000 字，纯扫描件需预先 OCR。DOCX 使用 python-docx，解析段落和表格，校验压缩包结构与解压规模。PDF、DOCX 提取文本上限六万字。
- 清洗统一 Unicode、换行和空格，去除零宽字符、Markdown 标题符号与链接地址。按句末或换行优先切分，长段按字符截断，PDF 不跨页。每份最多 512 块。LangChain Document 携带版本 UUID、标题、分类、修订号、清洗后字符范围与 PDF 页码。
- LangChain Embeddings 调用本地 BGE，英文先转小写，取 CLS 并归一化。Chroma 保存向量、片段和定位信息。真实模式显式配置远程向量时同时构建本地和远程两个集合，只有经审核的公开资料在脱敏后参与远程建库。本地工具与未授权查询始终使用本地索引。
- Spring 每次先构建新的 UUID 候选，成功后用短事务校验旧 revision、登记原件及块定位、原子发布和审计，再清除旧向量。候选失败时保留旧版本。删除先停用，从新请求白名单移除，再清理向量、元数据和原件。清理失败可重试删除。极端超时或进程崩溃可能遗留未发布的派生向量，需人工清理，模型无法指定白名单。
- Chroma 按 READY 白名单过滤，召回最多 4 × top_k 个候选，按原始余弦值过滤并对相同文本去重。空库或低于阈值返回空数组，不调用生成模型。持久化目录使用单 AI 进程，索引损坏可在保留原件的前提下切换空目录，再逐份重新索引。
- 自动规划需用户授权。Agent 在诊断和技能差距分析时可以主动调用 retrieve_knowledge，润色要求先尝试检索。明确选择本地目标则按已有工具依赖补齐证据。片段只支持通用建议，不能充当用户经历或新增技能的证据。润色结果的 sources 保存命中块标识，候选仍需逐句事实核验。
- 只有授权的自动模式或管理员显式勾选生成才调用聊天模型。LangChain 提示模板隔离不可信资料，发送脱敏问题和编号片段。服务端校验引用索引范围并映射真实来源，拒绝越界引用、额外链接和自造书名。格式错误、超时或模型不可用时返回检索原文。引用编号校验不能代替人工核实建议是否充分得到原文支持。

## 4. 已实现接口

所有管理接口以 `/api/v1/admin/knowledge` 为前缀，要求 ADMIN 和有效 JWT，使用统一响应信封。Java 向 Python 的 POST 请求仅发往 `/internal/v1/knowledge/index`、`/search`、`/delete`，携带内部凭据和 traceId。前端不直接访问 Python。

|方法和后缀|参数|成功时的 data|
|---|---|---|
|GET 根路径|无|categories、items。含 id、title、category、licenseNote、sourceUri、format、status、model、revision、sourceId、chunkSize、chunkOverlap、chunks、updatedAt|
|POST 根路径|multipart，file、category、licenseNote、approved=true，选填 chunkSize、chunkOverlap。替换需 replaceId 和 revision|id、revision、sourceId|
|POST /{id}/reindex|JSON，revision 必填，可调整 chunkSize、chunkOverlap|id、revision、sourceId|
|DELETE /{id}?revision=2|传当前版本号|null|
|POST /search|JSON，query 最多 240 字，选填 category、topK、threshold、generate|model、mode、citations、answer、references|

sourceId 标识本次发布，业务 id 在重建时保持不变。每个 citation 包含 title、text、sourceId、chunkId、revision、category、locator、score。references 为从 1 开始的引用序号。mode 取 empty、extractive、generated、generation_failed。Agent 工具保留结构化结果，SSE 输出受长度限制的建议与出处摘要。普通用户访问管理接口返回 403，版本冲突或重复内容返回 409，Python 拒绝解析返回 422，AI 不可用返回 502。

## 5. 实际验证 · 2026-12-26

Windows 本地开发环境，Python 3.11、MySQL 8 独立实例、Java 17、Chrome。验证仅使用人工构造资料和本项目原创知识。

|范围|操作与结果|
|---|---|
|AI|ai-service 内执行 uv sync --locked、uv run --locked ruff check app tests 和 uv run --locked pytest -q -s。34 项通过，含真实 BGE 回归。缺权重时 test_bge.py 明确跳过，其他测试无需密钥|
|业务|test_business.py 创建独立随机空库，执行三次迁移和 mvn clean verify。16 项通过。另在开发库完成 V2 升 V3。Java 测试替换 AI 客户端，另行完成真实 HTTP 联调|
|前端|frontend 下 npm ci、npm test、npm run build。28 项通过，类型检查与打包成功|
|端到端|Chrome 管理员登录、上传、替换、重建、删除、检索、空结果、Enter 和 Escape。1330 与 390 像素无横向溢出，测试未捕获页面异常或 HTTP 错误|
|索引|十份 Markdown 发布成功，重复运行跳过十份。真实 HTTP 上传 TXT、PDF 和 DOCX，PDF 命中定位至第 1 页。空白替换返回 422，旧版仍可查，新版发布和重建后旧键不再返回，删除后无该来源|
|召回|真实中文 BGE、临时 Chroma。11 条正例覆盖十类，全部首条命中预期分类。两条无关问题均为空。本机接口中，Java 研发加 SQL 问题得分 0.73846，Python 后端问题 0.61292。样例规模不足以推断生产准确率|
|Agent|真实 DeepSeek 对公开 STAR 问题完成自动规划、工具调用、带引用生成与审核。普通用户经 Java SSE 另测本地模式，正确返回 STAR 出处和无结果提示。诊断、润色、差距路径用真实 LangGraph 与 Chroma、可替换测试向量验证，未将个人简历外发|
|降级|关闭 AI 进程时检索返回 502 AI_UNAVAILABLE，列表仍为 200。重启可检索持久化数据。无授权、错误引用和脱敏通过离线测试|
|部署|dev.py smoke 9 项通过，docker compose config --quiet 通过。未启动容器，未联调第三方远程 Embedding、未压测或演练备份恢复|

可复核的测试代码见 [BGE 回归](../ai-service/tests/test_bge.py)、[知识库和 Agent 测试](../ai-service/tests/test_knowledge.py) 与 [Java 业务集成测试](../backend/src/test/java/cn/smartresume/BusinessTests.java)。
