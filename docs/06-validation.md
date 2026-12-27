# 06 M0 实际验证记录

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

**验证日期**　2026-12-25，Windows 11，PowerShell 7.6.9，工作区 E:\smart_resume。初始目录为空，无现有项目文件。以下结果限本机本次运行。文档中的业务接口、性能目标和 Agent 轨迹仍属设计。

## 1. 工具与结果

|范围|本机版本或命令|实际结果|
|---|---|---|
|前端|Node 22.17.1、npm 10.9.2，npm 11.21.3 生成依赖锁|npm ci 成功。Vitest 4 项通过，vue-tsc 严格检查与 Vite 7.3.8 生产构建通过，产物在 frontend/dist|
|Java|Microsoft JDK 17.0.14、Maven 3.9.16、Spring Boot 3.5.12、MyBatis-Plus 3.5.16|mvn -B -ntp clean verify 成功，7 项通过，0 失败、0 错误、0 跳过。打包产物 backend/target/smart-resume.jar 实际启动|
|AI 基础|uv 0.13.12 管理 CPython 3.11.16、FastAPI 0.168.4、Pydantic 2.14.4|uv sync --locked、compileall、Ruff 通过。pytest 7 项通过。Uvicorn 实际监听 127.0.0.1:8000|
|AI 可选依赖|uv sync --locked --all-extras|LangGraph 1.3.6、LangChain 1.7.1、langchain-openai 1.8.11、ChromaDB 1.5.9、PyMuPDF 1.28.2、python-docx 1.2.0 同环境导入成功。合成 PDF/DOCX 内存写入并回读成功。全量环境测试后重新同步基础依赖，pytest 仍为 7 项通过|
|数据库|MySQL Community 8.0.39，独立回环端口 13306|空库执行成功，23 张表、180 列、23 个主键、26 个外键、21 个唯一约束、26 个 CHECK。基线 V1 与 40/25/15/10/10 生效策略正确|
|约束|database/tests/constraints.sql|9 次非法写入均被预期错误码拒绝。事务回滚，用户与任务测试行均为 0。通过 local_mysql.py test 再次执行成功|
|本机开发|dev.py ai、backend、frontend，dev.py smoke|9 项通过，含 AI 无凭据 401 与合法凭据 200、Java 和 Vite 的存活 200、就绪 200 与匿名受保护路径 401、Vue 挂载点检查|
|Nginx|Windows Nginx 1.30.0，nginx -t，dev.py smoke-web|配置语法检查及 4 项 Web 冒烟通过。内部路径 HTTP 404，前端历史路由回退 200。下文说明本机替换项|
|Chrome|Playwright CLI 0.1.27|桌面 1440×900、手机 390×844 截图检查。关闭自动检测、手动刷新产生新检测编号、说明弹窗与 Esc 关闭均验证。正常场景无控制台错误或警告|
|容器配置|Docker CLI 29.6.1、Compose 5.2.0|两套 docker compose config --quiet 均通过，默认配置只有 frontend 发布回环 8088。Docker Desktop Linux 引擎不可用，未运行镜像构建和容器启动测试|

三端共 **18 项**自动化测试。9 次 SQL 约束负例、开发入口 9 项冒烟、Nginx 入口 4 项冒烟和浏览器操作独立计量，不重复累加为单元测试数量。

## 2. 复现与故障注入

按 [README](../README.md) 安装依赖、启动服务后运行 smoke。Java 自动化测试使用单元测试范围内的数据库替身和回环 HTTP 模拟服务。实际冒烟使用真实 MySQL、Java 和 FastAPI。前端状态单测模拟错误响应，页面运行时不提供模拟状态开关。

|试验条件|实际观察|
|---|---|
|数据库未启动，AI 正常|GET /api/v1/health/ready 返回 503，database.up=false、ai.up=true。建立 V1 后同一 Java 进程恢复 200|
|独立实例正常停止再重启|生产构建经本机 Nginx 显示 2/3，数据库标为异常。重启使用已有数据目录，手动重测回到 3/3|
|停止 FastAPI，数据库正常|经 Nginx 就绪接口返回 503，database.up=true、ai.up=false。Java 存活保持 200。重启后两套冒烟全部通过|
|凭据与角色|无效内部令牌被拒绝，外部跟踪号由 Java 重新生成。缺少或过期 JWT、错误签发方均返回 401，普通角色访问管理路径 403。管理员通过授权后对不存在的测试路由返回 404|
|数据库非法写入|跨用户版本、任务和报告 3 项，重复版本、重复生效策略 2 项，权重总和错误、负权重、无所有者私有 JD、越界分数 4 项|

Nginx 本机验证使用同一 server 配置，只替换监听为 127.0.0.1:8088、静态目录为本机 frontend/dist、上游为 127.0.0.1:8080，并加 Windows 主配置外层。容器内 DNS、Linux 镜像兼容性和卷持久化未由这项测试覆盖。

[正常桌面截图](images/desktop.png) · [手机截图](images/mobile.png) · [独立数据库停机截图](images/degraded.png)

## 3. 问题与修复

- 默认 python 指向 3.12，使用 uv 和 .python-version 锁定 3.11。系统已有 MySQL 3306 和其他前端 5173，改用 13306 与 5174。没有修改原 MySQL 服务、账号和数据。
- npm 10 无锁安装时出现 edgesOut 解析错误。使用项目级 npm 11 生成 package-lock.json，再用本机 npm 10 完成干净安装。Lucide 切换到 @lucide/vue，测试客户端改用当前 Starlette 支持的 httpx2，弃用提示消失。
- Windows MySQL 启动器与实际工作进程 PID 不同。启动脚本现通过专用凭据、回环端口和 @@datadir 精确核验归属，重新完成建库、状态查询、停止与重启。
- 验证日志中 Maven 插件提示 compilerVersion 参数已弃用，未影响 Java 17 编译。机器级 npm 配置存在 store-dir 提示，未改用户全局设置。
- 自动审批拦截了包含 docker desktop start --detach 的命令，反馈为策略阻止。随后检查 Docker Linux 引擎仍不可连接。已改用本机服务验证，容器构建、启动、重启及持久化仍待执行。
- 交付检查核对了 35 个 Markdown 本地链接和 23 张表的文档覆盖。检查 4 项本地随机凭据，均未发现于待纳入 Git 的文件或 frontend/dist。
- 测试结束已关闭本次启动的 Nginx、Vite、Java、FastAPI 和独立 MySQL。复查原有 3306、5173 仍由原进程监听。保留 .local/mysql8 开发库与 .env。自动审批以策略阻止拒绝批量清理 output 下两个临时数据库目录和 Nginx 测试目录，约 373 MiB，均已被 Git 忽略。

## 4. 不在本次通过范围

没有测试登录签发、业务级双用户访问控制、真实简历解析、脱敏出口、外部模型、Embedding 计算、Chroma 检索、LangGraph 动态执行、SSE 重连、匹配精度、PDF 简历导出、管理业务、并发压测或公网部署。没有创建默认管理员、伪造求职数据、调用付费模型或向外部发送简历。下一阶段任务在 [M1](../TASKS.md)。
