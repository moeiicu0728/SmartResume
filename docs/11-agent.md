# 智能求职助手实现与验收

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

2026-12-26。本阶段在既有 SmartResume 后端、Vue 和 MySQL 8 基础上增量实现。下文区分实际本地执行、测试替身与真实外部推理。

## 1. 运行方式

按[业务服务启动步骤](10-business.md)准备本机环境。已有 V2 库先升级 V3，安装本地向量模型并[发布示例](12-knowledge.md)。Python 3.11 环境需在 ai-service 运行 `uv sync --locked`。停止占用 jar 的旧 Java 进程后重新构建。分别启动 dev.py 的 ai、backend、frontend。登录后访问[智能求职助手](http://127.0.0.1:5174/assistant)。

|入口|行为|验证范围|
|---|---|---|
|模型自动规划|默认 AGENT_MODE=real。需在个人设置中授权外部访问。模型分别识别意图、规划、结合已有结果逐步决定动作。缺密钥或未授权时停止|已通过本机 OpenAI 协议替身测试，未接外部供应商|
|本地工具|用户明确选择目标，按所需产物的依赖关系补齐工具，不调用外部模型|已实连 Vue、Java、Python、MySQL 与 Chroma|
|隔离模型测试|AGENT_MODE=mock，测试进程通过 AGENT_MOCK_SCRIPT 传入节点响应数组。每次请求独立读取，缺失即失败。输出标明 Mock|模拟决策、真实图和工具，见 test_protocol.py|
|旧前端 dev:mock|历史纯界面原型|不可用于后端验收|

无密钥可先选择“搜索岗位”，输入 Java，随后选择“知识检索”询问项目经历写法。推荐模式输入技能词或星号。诊断、推荐和润色先添加简历附件，匹配、差距和润色还需选目标岗位。对比使用选中版本与前一版。导出仅支持已保存的非空版本，发送时需单独确认。自动规划无法自行授权导出。

模型配置只传给 Python。已有 .env 可追加以下名称或在启动前通过进程环境注入。Base URL 填 OpenAI 兼容服务根路径，通常以 /v1 结尾。仅允许 HTTPS 或回环 HTTP。修改后重启 Python。

|环境变量|用途|
|---|---|
|AGENT_MODE|real 或 mock，默认 real|
|LLM_BASE_URL、LLM_API_KEY、LLM_MODEL|LangChain ChatOpenAI 的地址、密钥与模型名|
|EMBEDDING_BASE_URL、EMBEDDING_API_KEY、EMBEDDING_MODEL|独立知识检索向量模型。未配置模型名使用本地 BGE 中文模型，已指定模型时配置错误不冒充语义检索|

## 2. 图、工具与证据

- [schema.py](../ai-service/app/schema.py) 定义内部 Scope、AgentState、Action、Plan、Review 和 Result。Spring 按 JWT 主体筛选会话、简历版本、前一版、指定 JD、最多 50 条公开岗位、技能词典和授权偏好。模型只能提交分类、计划和动作，禁止附加身份字段。
- [graph.py](../ai-service/app/graph.py) 中 intent_router 可提前追问，planner 产生计划，agent 结合实时产物选择 action，tool_executor 验参后执行并回到 agent。模型可以偏离计划。权限为 Java 白名单、目标所需权限、现有依赖和确认许可的交集。reviewer 失败可回到 agent 重新润色，final_response 汇总已核实结果。没有根据验收问句匹配关键词的调度器。
- 每任务最多 10 次工具调用、32 层图递归、120 秒总时限。模型单次调用约 16 秒，工具等待上限 20 秒。模型按 SDK 返回用量累计 12000 token，缺用量时估算，属于软预算。相同参数和审核轮次不可无进展重放。连接异常允许一次受限重试，超时不自动重复扣费调用。线程中已开始的文档计算在取消后可能继续到函数结束，不再向该任务发布结果。
- [tools.py](../ai-service/app/tools.py) 登记 11 个工具，统一校验和计时。parse_resume 通过 PyMuPDF、python-docx 读取原件，保留页码或段号和基础字段候选。手工版本读取已保存正文。extract_skills 保留技能证据路径，diagnose_resume 检查字段、重复表达与成果描述。compare_resume 计算逐字段变化。export_resume 只在确认后生成中文 PDF，内部 artifact 分块仅供 Java 保存。
- search_jobs 在授权快照内筛选，启用偏好时参考城市、岗位、技术方向、工作性质及期望月薪。match_job 调用 [matching.py](../ai-service/app/matching.py) 使用本地 BGE 项目向量、技能词典、月份区间、学历和专业加权评分，缺要求重归一。analyze_skill_gap 区分未体现和明确否认的技能。独立报告与助手共用[评分模块](07-matching.md)。
- retrieve_knowledge 根据 Spring 传入的已发布版本清单查询[持久化 Chroma 索引](12-knowledge.md)，返回文档名、来源、页段、修订标识、文本与分数。自动模式向决策器提供检索依据。没有把个人简历索引到公共集合。
- polish_resume 以已选岗位命中技能选择段落，按证据相关性重排完整句子、精简冗词或分点。模型可选择风格，原始简历不发送给生成模型。verify_resume 逐句核对允许的等价变化、职责、数字、技能、重复和岗位依据。重试先尝试分点，再保留原句突出技能。两轮后仍不通过则隔离候选，提示保留原文或补充事实。助手不写回简历版本。
- [gateway.py](../ai-service/app/gateway.py) 仅发送脱敏后的当前问题、有限的[会话摘要与授权偏好](14-memory.md)、公开知识与结构化进度。原件、简历正文、岗位描述、工具原始输出、用户标识及凭据不作为提示词。脱敏采用已知字段替换与规则复查，无法保证识别自由输入中的全部个人信息，外部模型接入前应继续评估漏检。

## 3. 接口与所有权

|方法和路径|用途|
|---|---|
|GET、POST /api/v1/conversations|返回本人最近 60 个会话及各 40 条消息，或创建新会话|
|DELETE /api/v1/conversations/{id}/memory、DELETE /api/v1/me/memory|分别清除单会话记忆、本人所有上下文和长期偏好，保留历史消息|
|PATCH、DELETE /api/v1/conversations/{id}|传 title 改名或删除本人会话，运行期间拒绝删除|
|POST /api/v1/conversations/{id}/stream|Bearer + JSON，按用户唯一 requestKey 拒绝重复执行，成功后返回 text/event-stream|
|POST /api/v1/runs/{id}/cancel|校验任务归属及运行状态后请求取消|
|GET /api/v1/runs/{id}/pdf|限本人成功导出且关联简历仍有效的 PDF|
|POST /internal/v1/runs/stream、/internal/v1/runs/{id}/cancel|仅 Java 携带 X-Internal-Token 和 X-Trace-Id 调用，禁止浏览器直连|

请求包含 message（1–4000 字）、requestKey（新 UUID）。可附 resumeId 和 versionId，二者同时出现。jobId 可选。不传 goal 进入模型自动规划。传入 parse、skills、diagnose、search、recommend、match、gap、knowledge、polish、compare 或 export 选择明确本地操作。移除材料传 clearResume 或 clearJob。仅 export 可传 confirmedExport=true，必须同时提交本轮明确确认的简历及版本。

外部事件按 id、event、data 分帧。data 使用统一信封，内部字段含 runId、seq、mode、status、tool、summary、durationMs、delta 或 resultRef。顺序为 task_started、plan_created、若干 tool_started 与 tool_completed、review_started、text_delta、task_completed。追问可提前完成，错误使用 error。最终文本通过审核后分块发送，不是直接透传模型推理流。Java 校验追踪号、任务和递增序号，不向前端暴露内部 PDF 分片。浏览器通过 fetch 读取 POST SSE。任务、消息及步骤写入既有 agent_runs、chat_messages、agent_steps 表，模型调用期间不持有数据库事务。尚未实现 Last-Event-ID 回放、重连续跑、导出过期清理和多进程取消协调。

## 4. 实测记录

在 Windows、Python 3.11、Java 17、MySQL 8 和 Chrome 下执行。自动化工具路径来自 pytest 的实际输出。问题意图和动作由测试模型明确提供，以下不衡量真实 LLM 理解准确率。

|脚本化决策输入|实际工具执行顺序|结果|
|---|---|---|
|帮我看看简历有哪些问题|parse_resume → diagnose_resume|SUCCEEDED|
|帮我找几个适合我的 Java 岗位|parse_resume → extract_skills → search_jobs → match_job|SUCCEEDED|
|针对这个岗位优化我的简历|retrieve_knowledge → parse_resume → extract_skills → match_job → polish_resume → verify_resume|SUCCEEDED|
|比较一下修改前后的简历|compare_resume|SUCCEEDED|
|第一次解析连接异常|parse_resume 失败 → parse_resume 成功 → diagnose_resume|SUCCEEDED|
|首轮候选含虚构成果|第一次核验拒绝，修正后核验通过|SUCCEEDED，retry_count=1|
|持续虚构职责、数字及技术栈|4 次准备工具 + 3 次润色和 3 次核验|WAITING_INPUT，retry_count=2|
|诊断期间尝试搜索岗位|search_jobs 被拒绝|WAITING_INPUT|

- ai-service 运行 uv sync --locked、uv run --locked ruff check app tests、uv run --locked pytest -q -s。23 项通过。合成 PDF 和 DOCX、跨工具权限、重复、超时、故障恢复、评分样本、脱敏和 SSE 鉴权均有断言。[完整测试轨迹](agent-tests.txt)。
- deploy/scripts/test_business.py 运行独立 MySQL 临时库 mvn clean verify，15 项通过、0 跳过。覆盖跨会话、他人附件、额外身份字段和导出授权。frontend 运行 npm ci、npm test、npm run build，28 项通过，构建成功。Windows 首次重装依赖因运行中的 Vite 锁定原生模块失败，停止该进程后重装成功并重新启动。
- 实连 Vite → Spring → FastAPI，使用本地工具模式和合成简历。诊断、Java 推荐、岗位润色、版本比较、技能差距、确认导出均 SUCCEEDED，PDF 下载有正确文件头。第七轮自动模式未授权，按预期返回 FAILED。读取到 14 条消息，随后删除临时会话并归档测试简历。
- Chrome 从真实登录入口进入助手验证连续岗位检索、知识检索、展开工具步骤、删除会话，390 像素视口无横向溢出，未发现页面异常和 HTTP 错误。dev.py smoke 9 项通过，docker compose config --quiet 通过。本节为助手首版记录。后续真实对话模型与本地 Embedding 验证见[知识库联调](12-knowledge.md)。
