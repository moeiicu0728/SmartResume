# 智历 SmartResume

让每一份简历，更接近理想岗位。

## Windows 独立桌面版 1.1.0

[下载 Windows x64 安装包](https://github.com/moeiicu0728/SmartResume/releases/download/v1.1.0/SmartResume-1.1.0-Windows-x64-Setup.exe) · [版本说明和校验文件](https://github.com/moeiicu0728/SmartResume/releases/tag/v1.1.0)

运行安装程序，安装后从桌面打开智历，注册本机账号。工作台顶部的 **API 设置** 支持配置、测试和删除个人密钥。无需 Docker。详见[桌面版安装和构建说明](docs/Windows桌面版.md)。桌面版与下方 1.0.0 容器版的数据分别保存。

本科毕业设计《基于大模型接口的简历润色与岗位匹配系统的设计与实现》。Vue 3 通过同源 `/api/v1` 访问 Spring Boot。Java 负责认证、权限、版本、任务及 MySQL 持久化，FastAPI 在内网执行 LangGraph、Chroma 检索、本地 BGE 匹配与 PDF 渲染。

[使用说明](docs/项目使用说明.md) · [系统部署](docs/系统部署说明.md) · [接口](docs/接口文档.md) · [数据库](docs/数据库设计.md) · [Agent](docs/Agent架构说明.md) · [匹配算法](docs/匹配算法说明.md) · [测试报告与完成度](docs/系统测试报告.md) · [答辩演示](docs/毕业答辩演示流程.md)

## 1.0.0 单机发行版

拿到 `SmartResume-1.0.0-linux-amd64.zip` 时，核对 SHA-256，完整解压。Windows 启动 Docker Desktop 的 Linux 容器后双击 **start.cmd**，或在 Linux x86-64 上执行 `sh start.sh`。首次启动自动导入四个镜像、建库、生成独立口令、配置中文向量模型并索引示例知识。打开[本机应用](http://127.0.0.1:18088)。演示账号为 `user@demo.invalid` 和 `admin@demo.invalid`，初始密码在解压目录 `state/demo/accounts.env`。

正式实例使用 `--server` 和独立管理邮箱，不播种任何演示账号、模拟岗位或示例知识。详见[发行包说明](deploy/runtime/README.md)及[组件来源](docs/第三方组件.md)。开发者可按[重新打包步骤](docs/系统部署说明.md#8-生成发行包)在 `output/releases` 生成源码包、单机包和校验值。请用原始 ZIP 交付，运行后的目录含本机秘密和业务数据。

## 从源码第一次运行

单机发行版已运行时无需再执行本节。源码演示同样使用 18088，需同时运行可在首次 init 后加 `--port 18089`。

推荐在仓库根目录打开 PowerShell 7，安装 Git、Python、uv 和支持 Linux 容器的 Docker Desktop。Compose 需支持 `--wait` 与 `run --env-from-file`。首次拉取镜像、依赖和校验过的 BGE 权重需要网络。宿主机无需预装 MySQL、JDK 或 Node 即可使用演示版。

```powershell
uv python install 3.11
uv sync --directory ai-service --locked
python -X utf8 deploy/scripts/fetch_embedding.py
python -X utf8 deploy/scripts/compose_demo.py init
python -X utf8 deploy/scripts/compose_demo.py up
python -X utf8 deploy/scripts/compose_demo.py seed
.\ai-service\.venv\Scripts\python.exe -X utf8 deploy/scripts/compose_demo.py knowledge
python -X utf8 deploy/scripts/compose_demo.py smoke
```

打开 [演示入口](http://127.0.0.1:18088) 或 [状态页](http://127.0.0.1:18088/status)。`user@demo.invalid` 和 `admin@demo.invalid` 的随机初始密码分别在本机 `.local/demo-stack-seed.env` 的 `DEMO_USER_PASSWORD`、`DEMO_ADMIN_PASSWORD`。也可自行注册。首次初始化可用 `init --port 18089` 换端口。重复初始化不覆盖已有配置，重复播种不重置密码。演示栈使用独立的数据库和卷。

- `seed` 创建两名演示用户、36 个模拟岗位及技能词典。`knowledge` 导入十份注明来源的原创示例。可使用 [答辩流程](docs/毕业答辩演示流程.md) 生成合成简历。
- 默认无需外部 API Key。助手中选择具体任务可运行本地工具，匹配采用真实向量计算。自动规划和生成式知识问答需要模型配置与授权。直接诊断和润色页面使用受约束的本地规则与检索。三类报告可根据薄弱项检索参考资料，另经明确授权和确认可生成带引用的改进建议。
- 可选真实模型。执行 `python deploy/scripts/dev.py init` 后在根 `.env` 填写 `LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`，再执行 `python deploy/scripts/compose_demo.py up --models`。仅向 AI 容器注入三个聊天配置。用户在个人设置中主动授权后才开启自动模式，调用可能产生费用。再次执行不带 `--models` 的 `up` 恢复隔离配置。
- 停止演示用 `python deploy/scripts/compose_demo.py stop`，恢复用 `up`。不要删除数据卷或把本地配置、数据库、简历、测试输出提交到仓库。

## 常规部署和开发

非演示栈执行 `python deploy/scripts/dev.py init`，确认根 `.env` 中的配置独立且未提交。完成权重下载后执行以下命令。已有数据卷先按[迁移手册](docs/数据库设计.md)核对版本。

```powershell
docker compose config --quiet
docker compose up -d --build --wait --wait-timeout 180
python -X utf8 deploy/scripts/dev.py smoke-web
```

默认仅发布本机 [8088](http://127.0.0.1:8088)，不附带默认账户。首次管理员、TLS 入口、备份恢复和开发库配置见[系统部署说明](docs/系统部署说明.md)。上线前需自行接入受信证书、出站控制、监控和备份。

开发时安装 Node 22.12+、JDK 17、Maven 3.9，先按上文准备 Python 环境和根 `.env`。下列命令使用独立的 Compose 项目启动开发数据库，不可与已有本地 MySQL 同占 13306。

```powershell
docker compose -p sr-dev -f docker-compose.yml -f deploy/compose.dev.yml up -d --wait mysql
npm --prefix frontend ci
mvn -f backend/pom.xml clean verify
# 分别在三个终端运行
python -X utf8 deploy/scripts/dev.py ai
python -X utf8 deploy/scripts/dev.py backend
python -X utf8 deploy/scripts/dev.py frontend
# 服务启动后在另一个终端运行
python -X utf8 deploy/scripts/dev.py smoke
```

访问 [开发前端](http://127.0.0.1:5174)，业务接口在 8080，内部服务在 8000。Java 在普通构建时跳过需专用数据库的集成用例。完整测试需按[系统测试报告](docs/系统测试报告.md)准备独立实例。独立 UI 演示仅通过 `npm --prefix frontend run dev:mock` 显式启用，带有 Mock 标识，不用于验收。

## 仓库导航

|位置|内容|
|---|---|
|[frontend](frontend)|用户端、管理端、服务层、隔离的 UI 原型与浏览器回归|
|[backend](backend)|Spring Boot 3、Security、JWT、MyBatis-Plus、业务控制器与集成测试|
|[ai-service](ai-service)|Python 3.11、FastAPI、LangGraph、向量检索、算法与离线评价|
|[database](database) 和 [knowledge](knowledge)|MySQL 8 迁移、字符集修复与原创公开知识样例|
|[deploy](deploy)|Nginx、开发配置、启动与验收脚本|
|[项目约定](AGENTS.md) 和 [开发计划](TASKS.md)|工程边界、测试要求及后续工作|

编号文档保留[原始需求](docs/01-requirements.md)、[架构设计](docs/02-architecture.md)、[历史验证](docs/06-validation.md)、[交互设计](docs/08-frontend.md)、[知识库](docs/12-knowledge.md)、[算法实验](docs/13-evaluation.md)和[记忆管理](docs/14-memory.md)。功能现状以本页顶部八份交付文档和当前代码为准。
