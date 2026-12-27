# Spring Boot 业务后端与联调记录

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

## 启动与体验

运行环境为 Windows、Java 17、Maven 3.9.16、MySQL 8.0、Python 3.12 本机辅助脚本和 Node。先按 [README](../README.md) 初始化 .env 和本机独立实例。下列命令在仓库根目录运行。MySQL 已运行时跳过 start。首次空库自动执行 V1、V2、V3。旧库先备份，再执行 migrate。demo 为可选步骤。

```powershell
$bin = 'D:\Program Files\MySQL\MySQL Server 8.0\bin'
python -X utf8 deploy/scripts/local_mysql.py start --bin $bin
python -X utf8 deploy/scripts/local_mysql.py migrate --bin $bin
mvn -f backend/pom.xml clean verify
python -X utf8 deploy/scripts/demo.py --bin $bin
```

以下各行分别在不同终端运行。打开 [登录页](http://127.0.0.1:5174/login)。JWT 仅驻留内存，刷新页面需重新登录。Java 业务接口不依赖 AI 在线，完整就绪检查要求 AI 在线。

```powershell
python -X utf8 deploy/scripts/dev.py ai
python -X utf8 deploy/scripts/dev.py backend
python -X utf8 deploy/scripts/dev.py frontend
```

|账号|初始密码位置|权限|
|---|---|---|
|user@demo.invalid|.local/demo.env 的 DEMO_USER_PASSWORD|普通用户|
|admin@demo.invalid|.local/demo.env 的 DEMO_ADMIN_PASSWORD|管理员|

密码由脚本首次随机生成，不进入 Git、前端构建或 SQL。仅显式开启 local-seed 且未启用 prod 时执行，限制在本机 127.0.0.1:13306/smart_resume，脚本核验数据目录。已有账号不会重置口令，改密后文件内初始值失效。重复初始化按邮箱、技能规范名与 demo_key 去重。不要将本地演示库或凭据迁入生产。常规启动与 Compose 不会创建演示账号。

## 已实现接口

均相对 /api/v1。除注册、登录和健康探针外使用 Bearer 令牌。统一 JSON 信封与跟踪号见 [05-api](05-api.md)。成功返回 200，文件下载为二进制。分页适用于简历、版本、岗位、管理列表，page 从 1 开始，size 默认 20、最大 100。返回 items、page、size、total。请求 JSON 不接受未知字段。

|方法与路径|请求与结果|
|---|---|
|POST /auth/register|email、displayName、password，密码 8–72 UTF-8 字节。返回个人资料，角色固定 USER|
|POST /auth/login|email、password，返回 accessToken、expiresAt、user。HS256 有效 30 分钟。注册、登录、改密共用单实例每来源地址每自然分钟 10 次限制|
|POST /auth/logout|撤销本账号全部 JWT。受保护请求逐次核验账号状态、角色与 tokenVersion|
|GET /me，PATCH /me|读资料，更新 displayName，可一起提交 preferences。返回 id、email、displayName、role、hasAvatar、primaryId|
|PUT /me/password|oldPassword、newPassword。成功后重新登录|
|POST /me/avatar，GET /me/avatar|multipart file，PNG/JPEG 最大 2 MiB、2048×2048，解码并重新编码为 PNG，仅读本人|
|GET、PUT、DELETE /me/preferences|roles、cities 各最多 8 项，writingStyle、memoryEnabled、externalAiEnabled。删除恢复默认，不触发模型调用|
|GET /dashboard，GET /templates|个人 resumeCount、lastResume、favorites；启用模板数组，模板标识为 code|
|POST /resumes，GET /resumes|title、可选 templateId，默认 classic。新建草稿含 V1；列表不含正文|
|POST /resumes/upload，GET /resumes/{id}/file|multipart file、可选 title 和 templateId。只收 PDF、DOCX，1 字节至 10 MiB。原件限本人下载|
|GET、PATCH、DELETE /resumes/{id}|详情含 current；更名传 title、baseRevision、可选 templateId。删除传查询参数 baseRevision，归档简历并清理原件，旧版不可再读|
|POST /resumes/{id}/copy，PUT /resumes/{id}/primary|复制当前结构化内容和模板，不复制附件；设置默认简历|
|GET、POST /resumes/{id}/versions|按版本倒序列出；保存传 baseRevision、content、可选 title 和 templateId。正文为 basics、education、skills、experiences、projects，详见 [Content](../backend/src/main/java/cn/smartresume/resume/Content.java)|
|GET /resumes/{id}/versions/{vid}，POST /resumes/{id}/restore|按所属简历获取快照；恢复传 baseRevision、versionId，创建新版本。版本返回 id、no、templateId、source、createdAt、content|
|GET /jobs，GET /jobs/{id}|本人私有或已发布公共 JD。可按 keyword、city、skillId、scope 过滤。scope 可选 ALL、PRIVATE、PUBLIC、FAVORITE|
|PUT、DELETE /jobs/{id}/favorite|收藏或取消收藏公开岗位，按当前用户幂等|
|POST /jobs/private，PATCH、DELETE /jobs/private/{id}|创建、整表单更新或归档本人私人 JD。更新体传 revision，删除用查询参数 revision|
|GET /admin/stats|用户总数、启用用户、在用简历、已发布公共岗位、启用技能|
|GET /admin/users，PATCH /admin/users/{id}/status|按 email、status 过滤。传 status 为 ACTIVE 或 DISABLED。禁止自停用，状态变更撤销旧令牌|
|GET、POST /admin/jobs，GET、PATCH /admin/jobs/{id}|仅公共岗位。列表按 keyword、status 过滤。新建默认 DRAFT，整表单更新需 revision|
|PUT /admin/jobs/{id}/status|revision、status，允许 DRAFT、PUBLISHED、ARCHIVED|
|GET、POST /admin/skills，PATCH /admin/skills/{id}|按 keyword 过滤。写入 canonicalName、category、aliases 数组和 enabled，NFKC、大小写及空白归一化，全局别名唯一。停用保留关联|

岗位表单必需 title 和 description，可选 company、city、salary、industry、scale、degree、experienceMonths、majors、skills。技能应为已启用规范名或别名。管理端另可传 status。修改时提交完整表单，未提供的可选字段会清空。用户端不能指定所有人。示例为创建私人岗位的请求体。

```json
{"title":"Java 开发","city":"杭州","description":"参与业务接口开发与单元测试。"}
```

登录失败、过期或撤销返回 401，普通用户访问管理接口返回 403，越权访问个人资源或不存在返回 404。参数错误 400，重复或版本冲突 409，文件过大 413，格式错误 415，限流 429。用户写操作记录路由、跟踪号与 HTTP 状态。管理变更同时写入 admin_audit_logs，事务失败时不留成功审计。

## 文件与 AI 边界

PDF 使用 PDFBox 读取页树并拒绝加密或无页文档。DOCX 检查 ZIP、内容类型、主文档命名空间与正文结构，禁用外部实体，限制 1024 个条目和 32 MiB 总展开量。文件按随机键存入 MySQL 私有表，写入与元数据同事务。类型检查不等于恶意文件扫描，正式上线需补齐隔离扫描与存储容量治理。

AiClient 提供健康检查、取消、SSE 转发。内部认证与 UUID 追踪沿用健康协议。探针连接/读取超时 1/2 秒，工作请求 2/25 秒；流检查任务 ID、序号、跟踪号、事件与字段白名单，限制帧长度和读取时长。只接受服务端已授权、已脱敏的输入。真实 Python 当前只提供健康接口，未开放浏览器任务入口。事件持久化、断流恢复、脱敏和工具执行留给后续阶段。

## 2026-12-26 验证

- 独立开发库从 V1 的 23 表增量升级到 V2 的 26 表。demo 连续执行两次，最终 2 个账号、36 个模拟岗位、14 个技能。六个方向各六条。
- `python -X utf8 deploy/scripts/test_business.py $bin` 核验 @@datadir 后创建随机临时库并执行 V1、V2，调用 mvn clean verify，最后回收临时授权和本次临时库。14 项全部通过，无跳过。普通 mvn clean verify 未设置专用环境时会跳过 5 项 MySQL 集成测试。Windows 构建前先停止占用同一 jar 的旧进程。
- MockMvc 接入真实 MySQL 和安全链，覆盖并发注册、错误口令、停用和重启用、改密撤销、退出、双账号简历与私有 JD 隔离、版本冲突与恢复、文件授权、岗位发布编辑和下架、收藏、技能别名冲突与审计。DOCX 使用合成 OOXML 单测。SSE 使用本机 HTTP 替身验证认证、跨任务拒绝、字段过滤及错误处理。
- 前端 npm ci、npm test（28 项）、npm run build 通过。Chrome 实连 Vue → Java → MySQL，以键盘提交登录，确认 36 岗位、收藏与取消、简历创建并保存到 V2、移除、私人 JD 保存与移除、退出、管理员统计及用户/岗位/技能列表。390 像素视口技能页无横向溢出。浏览器流程未发现页面异常或 HTTP 错误。头像、改密和管理写操作以接口测试为主。
- `python -X utf8 deploy/scripts/dev.py smoke` 9 项通过。docker compose config --quiet 通过，容器启动未验收。Python 无代码变动，未重跑 Python 单测。
- 当前 Vue 默认从真实接口分批加载完整工作区，大规模数据需继续优化分页与懒加载。显式 dev:mock 仅保留旧 UI 原型，独立于业务模式。未验收真机与生产反向代理下的限流策略。
