# 05 前后端与内部接口设计

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

**当前版本**　[业务接口逐项说明、参数、示例及验证记录](10-business.md)为本阶段执行契约。第 4–6 节保留目标设计，两者有差异时优先使用实装清单。真实上传返回 200 和可编辑草稿。助手已提供[会话、任务流、取消与导出接口](11-agent.md#3-接口与所有权)。知识库当前契约见[检索与管理](12-knowledge.md)。独立持久化匹配报告及通用异步任务接口仍为草案。

### 已实装的岗位匹配接口

浏览器携带 JWT，经 Java 访问。评分结构见[算法说明](07-matching.md)，实验格式见[评价说明](13-evaluation.md)。以下同步接口优先于文末通用任务草案。

|方法与路径|入参|返回与限制|
|---|---|---|
|POST /api/v1/matches|resumeId、versionId、jobId、revision 为正整数|data.id 与 data.result。岗位版本冲突 409，归属错误 404，无可计分维度 422。客户端不能指定身份、权重或分数|
|GET /api/v1/matches|page、size|仅本人未归档简历的报告，按编号降序。items 包含 job 快照、details 结构化结果和简历版本|
|DELETE /api/v1/matches/{id}|报告编号|删除本人的独立报告及关联评分任务|
|POST /internal/v1/match|resume、job、dictionary、weights、as_of|仅 Java 内部调用，返回融合分、明细和两个基线，要求内部认证和追踪号|

岗位写入及响应新增 bonus 优先技能，skills 表示必备技能。两者都使用启用中的词典，别名重复按技能 ID 去重，必备优先。简历版本支持 freshGraduate 及 experiences[].type，取 intern 或 formal。

## 1. 协议与通用响应

- 浏览器使用同源 `/api/v1`，所有业务路由表均省略此前缀。内部接口使用 `/internal/v1`，由 Java 发起。JSON 为 UTF-8、字段为 camelCase，ID 在 JSON 中为十进制字符串，时间为 ISO 8601 UTC。
- HTTP 状态保留语义。普通响应有 code、message、data、traceId 四个字段。成功 code 为 OK。错误 data 通常为空，参数错误可带字段名和原因，就绪故障保留分项。X-Trace-Id 与响应体一致，Java 生成 UUID 并传给 Python。响应不得泄露堆栈、密钥、SQL 或个人原文。
- 受保护资源用 `Authorization: Bearer <accessToken>`。当前签发 30 分钟有效的令牌，包含 sub、iss=smart-resume、iat、exp、roles、tokenVersion。浏览器保存在内存，过期重新登录。管理端还须有 ADMIN 角色。私人资源的归属不从请求体读取。
- 分页列表默认 page=1、size=20，size 限 1–100。返回 `{items, page, size, total}`，排序字段白名单，时间相同按 ID 稳定排序。消息按 beforeId 游标读取。请求验证先检查类型、长度、枚举和范围，再校验资源和状态。
- 文件流与 SSE 是传输例外。流建立前返回标准 JSON 错误，流中以有类型的事件终止。文件成功写入二进制并附 Content-Type、Content-Disposition 和 X-Trace-Id。

## 2. M0 已实现接口

|请求|权限及参数|成功结果|故障语义|
|---|---|---|---|
|GET /api/v1/health|匿名，无业务参数|200，data.status=UP|仅说明 Java 可响应，无法连接时客户端显示未测得|
|GET /api/v1/health/ready|匿名，无业务参数|200，UP，含 database 和 ai|503，DEPENDENCY_UNAVAILABLE，DOWN，仍返回两项独立结果|
|GET /internal/v1/health|仅内部，X-Internal-Token 必填，X-Trace-Id 可选|200，data.status=UP，合法 UUID 沿用，否则生成新值|401 UNAUTHORIZED，无效方法 405。无对外文档入口|

以下为本机依赖故障时实际返回的一次响应。耗时为 Java 端探测的整数毫秒，成功与否以 up 判断。浏览器独立测量存活接口往返时间。

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "message": "部分依赖不可用",
  "data": {
    "status": "DOWN",
    "database": { "up": false, "durationMs": 2626 },
    "ai": { "up": true, "durationMs": 342 }
  },
  "traceId": "42158469-0aab-45f7-8010-7d2c2e68dfc8"
}
```

Java 数据库连接池获取超时 2500 ms，内部 HTTP 连接 1 秒、读取 2 秒。浏览器存活检查等待 4 秒，就绪等待 10 秒。UI 前台每 30 秒自动刷新，可手动关闭。只调用相对路径，避免直接访问 Python。

## 3. 后续通用错误、并发与重试

|HTTP|业务码|调用方处理|
|---|---|---|
|400 / 415|INVALID_REQUEST / UNSUPPORTED_MEDIA_TYPE|定位字段或文件类型，修改后提交|
|401 / 403|UNAUTHORIZED / FORBIDDEN|重新认证或停止越权操作；禁止自动重复登录|
|404 / 405|NOT_FOUND / METHOD_NOT_ALLOWED|缺少资源或所有者不匹配统一 404，错误方法按路由处理|
|409|REVISION_CONFLICT / IDEMPOTENCY_CONFLICT / INVALID_STATE|重新加载，人工处理版本差异，不覆盖他人更新|
|413 / 422|FILE_TOO_LARGE / UNREADABLE_FILE / INSUFFICIENT_REQUIREMENTS|缩小文件、换文档或补充 JD 证据|
|429|RATE_LIMITED|遵循 Retry-After，禁用高频重试|
|500 / 503 / 504|INTERNAL_ERROR / DEPENDENCY_UNAVAILABLE / UPSTREAM_TIMEOUT|保留 traceId，查询原任务，确认未执行才允许重试|

- 查询只在短暂网络失败时退避重试一次。创建长任务需要 `Idempotency-Key`，长 16–64，ASCII 字母、数字、连字符或下划线。用户、键相同且内容摘要一致时返回原 runId，不一致时返回 409。上传摘要包括文件摘要。状态或历史写操作须使用条件更新，非幂等 POST 不自动重放。
- 简历正文带 baseRevision，岗位编辑带 revision，修改当前状态时须验证新旧状态合法。成功创建一般返回 201，异步处理返回 202 与 Run，已完成变更返回 200。删除前 UI 展示影响，重复删除按所有者查询返回 404。
- 拟定开发限额为每 IP 每分钟 10 次登录尝试、每用户每分钟 5 次新 AI 任务、同时最多 2 个活跃任务。探针限速由后续网关策略单独配置。公开文档的示例不会包含凭据。兼容更新只追加可选字段，破坏性变更另开 /v2。

## 4. 求职者接口草案

除注册和登录外均要求已登录。资源的读取、写入、下载、归档和流订阅都在 Java 校验归属。花括号表示路径参数。

### 账号、偏好与工作台

|关联|方法与路径|输入|返回 data 与规则|
|---|---|---|---|
|U01|POST /auth/register|email ≤254、password 8–72 字节、displayName 1–64|User，邮箱唯一，服务端固定新角色 USER|
|U01|POST /auth/login|email、password|accessToken、expiresAt、user。凭据不匹配统一 401|
|U01|POST /auth/logout|无|退出确认，递增令牌版本，撤销本账号现有会话|
|U02|GET /me，PATCH /me|更新只接受 displayName、avatarKey|User 仅含 id、email、displayName、avatarKey、role|
|U02|GET /me/preferences，PUT /me/preferences|roles、cities、expectedSalary、directions、workType、writingStyle、memoryEnabled、externalAiEnabled|过滤后的偏好。两种授权相互独立|
|U02|DELETE /me/memory|确认清除|清空偏好及本人所有会话上下文，保留聊天记录和外部模型授权|
|U02|DELETE /me/preferences|确认清除|恢复默认关闭，删除长期偏好与派生摘要|
|U03|GET /dashboard|无|resumeCount、recentReports、lastResume，空数组和空值合法|

### 简历、版本与导出

|关联|方法与路径|输入|返回 data 与规则|
|---|---|---|---|
|U04–05|POST /resumes/upload|multipart file、title，可选 templateId，幂等键|202，resumeId、runId、status。校验 PDF/DOCX 签名与 10 MiB 限制|
|U06|POST /resumes，GET /resumes|创建传 title 1–128，列表传分页与状态|草稿 Resume 或 Resume 分页|
|U05–06|GET /resumes/{id}，PATCH /resumes/{id}|更新仅 title、templateId、baseRevision|Resume 和已确认当前内容，过期编辑返回 409|
|U06、U09|POST /resumes/{id}/versions|baseRevision、content，或 candidateRunId 和 acceptedPaths|新 Version。服务端重构已接受的差异，核对候选所属版本及验证状态|
|U10|GET /resumes/{id}/versions，GET /resumes/{id}/versions/{vid}|分页或指定版本|版本列表或完整快照，版本必须属于该简历|
|U09–10|GET /resumes/{id}/diff|fromVersionId、toVersionId 或 candidateRunId 二选一|changes[{path,before,after,evidenceRefs}]|
|U10|POST /resumes/{id}/restore|baseRevision、versionId|新增 RESTORE 版本，不更改旧正文|
|U10|DELETE /resumes/{id}|baseRevision、确认标志|归档状态，关联报告按保留规则处理|
|U18|GET /templates，GET /templates/{id}|分页或模板 ID|启用模板元数据和限定布局，不能返回可执行脚本|
|U19|GET /files/{id}/download|文件 ID|本人已完成且未过期的 PDF，过期提示重新生成|

Resume 含 id、title、status、revision、templateId、updatedAt。Version 含 id、resumeId、versionNo、source、createdAt、content。解析结果先作为 run.result 中的候选，经确认后才创建版本。content 按[数据字典](03-database.md)校验，日期区间不能颠倒。

### 岗位、分析、会话

|关联|方法与路径|输入|返回 data 与规则|
|---|---|---|---|
|U11|GET /jobs，GET /jobs/{id}|keyword、city、skillId、scope、分页|Job 列表或详情。公开已发布或本人私人，其他返回 404|
|U12|POST /jobs/private|title 1–128、description 1–20000，可选 city、company、requirements|Job，强制 PRIVATE 和本人所有|
|U12|PATCH /jobs/private/{id}，DELETE /jobs/private/{id}|revision、更新字段或归档确认|更新后 Job，不能转公开|
|U05、U07–08、U13–17、U19|POST /runs|type、按类型校验的 input、幂等键|202，Run，冻结授权输入与配置引用|
|U17|GET /runs/{id}，POST /runs/{id}/cancel|已授权任务 ID|状态、result、errorCode 或取消结果。终态不能被覆盖|
|U17|GET /runs/{id}/events|Accept 为 text/event-stream，可选 Last-Event-ID|进度与结果引用，详见第 6 节|
|U14、U16、U20|GET /reports，GET /reports/{id}|type、resumeId、from、to、分页|摘要列表或报告详情，保留当次证据和版本|
|U20|DELETE /reports/{id}|确认删除|删除结果，同时移除任务中的重复结果引用|
|U17|POST /conversations，GET /conversations|无请求体|新建返回 id，列表返回本人最近 60 个会话，每个最多 40 条消息和材料引用、任务状态、摘要标志|
|U17|PATCH /conversations/{id}|title|修改本人会话名称|
|U17|POST /conversations/{id}/stream|message、requestKey、可选 goal、resumeId + versionId、jobId、clearResume、clearJob、confirmedExport|省略材料会沿用已授权选择，清除标志与对应 ID 互斥。[记忆规则](14-memory.md)|
|U17|DELETE /conversations/{id}/memory|确认清除|重置当前上下文并保留消息，进行中返回 409|
|U17|DELETE /conversations/{id}|确认删除|删除会话、消息、关联聊天任务及摘要，进行中返回 409|

Job 包含 id、title、company、city、description、visibility、status、revision 及 requirements。requirements 包含 skills、experienceMonths、education、majors。Run 包含 id、type、status、createdAt、result、errorCode。候选改写不等于新简历版本。

|type|input 必需字段|可选项与输出|
|---|---|---|
|PARSE|resumeId、fileId|用于重试本人上传；返回结构化候选、warnings|
|DIAGNOSIS|versionId|可选 jobId，返回问题清单和 reportId|
|POLISH|versionId、paths|可选 jobId、style，返回 changes、verification，需用户采纳|
|MATCH / GAP|versionId、jobId|返回 reportId。匹配报告结构见[评分设计](07-matching.md)|
|RECOMMENDATION|versionId|city、keywords、limit 1–50，返回排序岗位及逐项依据|
|CHAT|conversationId、message 1–4000 字|可选 versionId、jobId、previousRunId。返回消息、引用或待澄清字段|
|EXPORT|versionId、templateId、confirmed=true|返回 fileId、expiresAt，之后走授权下载|

## 5. 管理接口草案

以下路径再加 `/admin` 前缀，完整示例为 `/api/v1/admin/stats`。均要求 ADMIN 且账号有效。写入同时记录审计人、动作、对象、跟踪号和结果码。除明确标注外，GET 集合接受分页与状态过滤，POST 返回创建对象，PATCH 返回更新对象。

|关联|方法与相对路径|关键字段与限制|
|---|---|---|
|A01|GET /stats|from、to，返回用户、岗位、任务、成功率、耗时与计量汇总，禁止返回原文|
|A02|GET /users，PATCH /users/{id}/status|email、status 筛选；ACTIVE 或 DISABLED，检查最后一个有效管理员|
|A03|GET、POST /jobs，PATCH /jobs/{id}，PUT /jobs/{id}/status|公共 Job、revision，状态 DRAFT/PUBLISHED/ARCHIVED|
|A04|GET、POST /skills，PATCH /skills/{id}|canonicalName、category、aliases、enabled，别名冲突返回 409|
|A05|GET、POST /templates，PATCH /templates/{id}/status|code、version、name、layout、enabled；更新布局新增版本|
|A06|GET、POST /knowledge，POST /knowledge/{id}/reindex，DELETE /knowledge/{id}?revision=，POST /knowledge/search|[已实装](12-knowledge.md)。列表不分页，上传 file、category、licenseNote、approved，可指定 replaceId 和 revision。重建同步返回 200，检索可选择生成建议|
|A07|GET、POST /models，PATCH /models/{id}|purpose、providerRef、modelName、parameters、enabled，拒绝密钥和任意 URL|
|A08|GET、POST /prompts，PUT /prompts/{id}/activate|scenario、body、version。变量白名单，激活旧版即回退|
|A09|GET /ai-logs|from、to、traceId、modelConfigId、resultCode，返回安全计量字段|
|A10|GET、POST /matching-policies，PUT /matching-policies/{id}/activate|五项百分比最多两位小数，校验总和与并发冲突|

## 6. 内部调用和流式契约草案

- POST /internal/v1/runs/stream 由 Java 请求，带 X-Internal-Token、X-Trace-Id、runId、scope、allowedTools、deadline、type、input、policy 和经授权的上下文。文件解析用 multipart 独立文件流与 JSON 元数据。禁止传数据库连接、任意文件路径、用户 JWT 和模型密钥。
- POST /internal/v1/runs/{id}/cancel 发出协作式取消信号。知识接口为 POST /internal/v1/knowledge/index、/internal/v1/knowledge/search、/internal/v1/knowledge/delete，通过版本 UUID 管理派生索引。导出由 POST /internal/v1/render 在授权条件下返回 PDF 流。所有内部调用均需服务认证，内部错误按统一信封返回。
- Java 通过同源 fetch 读取 GET /runs/{id}/events，携带 Bearer 头。禁止把 JWT 写入 URL。响应为 text/event-stream，禁缓存、禁代理缓冲。每条有序事件包括 id、event、data，data 为含 code、message、traceId 和 data 的 JSON，嵌套数据包含 runId、seq、status、tool、summary 或 resultRef。
- 事件类型为 accepted、progress、tool_started、tool_finished、delta、needs_input、completed、failed、cancelled。只发布可公开的动作和结果，禁止转发内部推理及原始工具参数。15 秒无数据发注释心跳。用户取消通过单独 POST，关闭订阅不等于取消任务。
- 客户端按 seq 去重，断线后携带 Last-Event-ID，服务端重新鉴权再回放安全事件。超出保留窗口改用 GET /runs/{id} 补取最终状态。终态只接受一次。流中失败用 failed 结束，不尝试变更已经发送的 HTTP 状态码。

## 7. 契约测试

[本阶段集成测试](10-business.md)覆盖账号、权限、简历、岗位、技能及文件。M0 自动化覆盖存活、就绪、故障、内部令牌、追踪号、JWT 过期、签发方和角色。后续按编号补齐请求校验、错误码、角色矩阵、双用户隔离、幂等重放、断流恢复、文件过期、敏感输出拦截与新旧客户端兼容。任何路由从草案转为已实现时同步补充成功样本和测试证据。
