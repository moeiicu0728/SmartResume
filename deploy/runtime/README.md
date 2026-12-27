# 智历 SmartResume 单机交付版

本包针对 **Docker 的 Linux x86-64 容器**。Windows 电脑请先安装并启动 Docker Desktop，切换为 Linux 容器。Linux 使用 Docker Engine 和 Compose 插件。Compose 需支持 `!override`、`--wait` 和 `run --env-from-file`，实测版本见[测试报告](../../docs/系统测试报告.md)。建议为解压、镜像、卷和备份预留至少 10 GB 可用空间。

包内有四个服务镜像、中文 BGE 模型、知识样例、合成简历与完整源码。启动时不需要 Maven、Node、uv、外部模型密钥或下载镜像。仅在 Windows 发行版中附带未签名的 SmartResume.exe。若本机政策不允许运行，请改用可审核的 `python -X utf8 smartresume.py`，不要关闭安全软件。

## 我只想启动演示

1. 比对发布的 SHA256SUMS.txt。完整解压到本机可写目录，勿直接在压缩包中双击。Windows 双击 **start.cmd**。也可在解压根目录按下表执行。
2. 首次启动将导入本地镜像、生成随机口令、创建新库并建立向量索引。等到出现就绪信息后打开 [智历](http://127.0.0.1:18088)，可从 [状态页](http://127.0.0.1:18088/status) 复查依赖。后续启动沿用数据，不重复播种或重置密码。
3. 演示用户 `user@demo.invalid` 和管理员 `admin@demo.invalid` 的初始密码见本机 `state/demo/accounts.env`。也可注册新用户。上传 `samples/synthetic.docx` 或 `samples/synthetic.pdf`，建议按[演示路线](../../docs/毕业答辩演示流程.md)体验。
4. 默认无外部模型，助手下拉选择具体的本地工具。系统使用实际向量、知识库和业务接口。演示岗位与样本均为模拟数据。需要模型自动规划时见下文。
5. 双击 **stop.cmd** 停止演示。关闭终端或浏览器不会停止 Docker 容器。不要用删除卷的方式重启。

|动作|Windows PowerShell|Linux 或 Python 3.10+|
|---|---|---|
|完整性检查|`.\SmartResume.exe verify`|`python3 smartresume.py verify`|
|启动或恢复演示|`.\SmartResume.exe up`|`sh start.sh`|
|检查依赖|`.\SmartResume.exe status`|`python3 smartresume.py status`|
|停止演示|`.\SmartResume.exe stop`|`python3 smartresume.py stop`|
|导入全部镜像|`.\SmartResume.exe load`|`python3 smartresume.py load`|

网络池不足时，先核对无其他使用者的旧实例。在其原安装目录执行 `stop --release-networks --name <旧实例名>`，正式实例加 `--server`。该命令只回收对应实例的容器和网络，保留数据库和索引卷，下次 up 自动重建容器。不要全局清理 Docker 数据。

端口占用时，首次运行可改用 `up --port 18090`。已安装实例在停止后修改 `state/demo/config.env` 的 WEB_PORT 再启动。不确定来源时，不要运行安装程序或加载镜像。摘要可用于发现内容变化，请从可信渠道核实摘要文件。

## 创建不含演示数据的实例

在 PowerShell 中执行。请将邮箱替换为实际管理邮箱，Linux 下将程序名替换为 `python3 smartresume.py`。

```powershell
.\SmartResume.exe up --server --admin-email admin@example.org --port 8088
.\SmartResume.exe status --server
.\SmartResume.exe stop --server
.\SmartResume.exe up --server
```

正式实例使用 `state/server`、独立数据库和卷。首次在空库中引导唯一管理员，初始口令见 `state/server/accounts.env`。请立即改密并安全保管凭据。没有演示岗位或知识，管理员应发布有使用许可的内容。普通用户自行注册。可用 `--name` 指定其他实例名，后续管理命令须传相同的名称和模式。

发行版只监听 **127.0.0.1**。生产接入应通过受控的 HTTPS 反向代理，关闭对 SSE 的缓冲，限制请求体并设置合适的上游超时。部署前核对隐私政策、联网策略、备份和数据保留要求。源码版提供单独的 TLS 叠加文件。详见[部署手册](../../docs/系统部署说明.md)。

## 切换外部模型

只编辑本机 `state/<实例名>/config.env` 的指定字段，一行一项，不加空格。不要修改已建库的口令或数据库名。模型配置全部留空时，AI 服务只加入内部网络。

- 可选填写 LLM_BASE_URL、LLM_API_KEY、LLM_MODEL 三项。地址使用可信的 HTTPS OpenAI 兼容端点。
- 向量检索默认使用包内 BGE。如启用远程向量模型，需要单独填写 EMBEDDING_BASE_URL、EMBEDDING_API_KEY、EMBEDDING_MODEL 并重新索引。岗位评分仍使用本地 BGE。
- 重新执行对应实例的 `up` 后，在管理端检查大模型配置。用户在“个人设置”授权外部模型访问并保存，随后可选择“模型自动规划”。调用可能产生费用。要恢复离线模式，清空六项并执行 `up`。
- 不要把运行后的安装目录重新打包给他人。state 中有本机凭据和可能包含个人信息的备份。共享时请使用原始 ZIP。

## 备份与新实例恢复

```powershell
.\SmartResume.exe backup
.\SmartResume.exe restore --name recovery --port 18091 --backup-dir ".\state\demo\backups\实际的时间目录"
.\SmartResume.exe status --name recovery
```

正式实例的备份和恢复命令均需附加 `--server`。备份会暂停 Web、业务和 AI，导出数据库及向量索引后恢复服务。仅从同版本、同模式、可信来源的备份恢复。将备份复制到独立加密存储。恢复仅允许不存在的新实例名，使用原账号和现有密码，服务密钥重新生成，外部模型需重新配置。回退可停止新实例并回到原实例。数据卷与当前 Docker 上下文绑定，换电脑需要用备份恢复。

若健康检查失败，请先运行 `docker compose ls -a`，核对项目 `srpkg-demo` 或 `srpkg-server`。检查引擎、端口、磁盘、证书和配置完整性。因凭据风险，排障时不要公开未脱敏的 Compose 配置、环境文件和备份。

## 资料

`source/smart-resume/` 内含源码和开发环境说明。切勿在发行程序的 state 目录配置开发环境。[项目使用](../../docs/项目使用说明.md) · [接口](../../docs/接口文档.md) · [Agent](../../docs/Agent架构说明.md) · [算法](../../docs/匹配算法说明.md) · [数据库](../../docs/数据库设计.md)。第三方组件见 [来源清单](../../docs/第三方组件.md)。模型权重和第三方软件沿用各自的许可条件。
