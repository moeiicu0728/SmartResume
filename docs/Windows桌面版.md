# 智历 SmartResume 1.1.0 · Windows 桌面版

## 安装

1. 从 [GitHub Release](https://github.com/moeiicu0728/SmartResume/releases/tag/v1.1.0) 下载 **SmartResume-1.1.0-Windows-x64-Setup.exe** 与同名 .sha256 文件。通过 PowerShell 的 `Get-FileHash .\SmartResume-1.1.0-Windows-x64-Setup.exe` 比对。安装程序没有代码签名，若设备策略阻止运行，请勿关闭安全防护。
2. 使用 Windows 10/11 x64，预留 3 GB 空间。需要 .NET Framework 4.8 和 Microsoft Edge WebView2 运行时。安装包内置 Java 17、Python 3.11、MySQL 8.0、前端与中文向量模型，无需 Docker。首次运行需等待数据库与十份知识文档初始化。
3. 双击安装程序，在当前用户下安装。从桌面或开始菜单打开“智历 SmartResume”。首次使用点“立即注册”，创建本机账号。桌面实例与 Docker、其他电脑和其他 Windows 用户的数据相互独立。演示岗位来自模拟数据。
4. 关闭窗口会停止桌面实例。卸载保留数据，重新安装可继续使用。初始管理员信息设计为按 F1 后确认查看，请在私密环境下操作。

## 连接个人 API

在 **工作台 → API 设置** 选择 DeepSeek、OpenAI、通义千问或硅基流动。填入服务商提供的模型 ID 和新建的 API Key，确认“允许外部模型访问”。点击“测试连接”后再“保存配置”。测试单独发送固定短句，不发送简历，可能产生少量费用。保存后在智能求职助手选择“模型自动规划”。无需编辑环境文件。模型需支持当前应用的 OpenAI 兼容聊天与结构化响应，连接成功仅表示接口能响应。

- 系统仅允许预设 HTTPS 服务商，禁止任意 URL。更换服务商必须重新输入对应密钥，同一服务商留空可沿用。管理员停用模型时，个人设置无法绕开该策略。
- 密钥由 Java 按账号和服务商加密存储，浏览器不持久化密钥，接口不回显。删除配置会同时关闭外部访问。个人设置可随时撤销授权，已发出的请求可能继续执行。曾经公开或发到聊天中的密钥请先撤销并重新生成。
- 本地解析、编辑、规则诊断、受约束的润色、匹配和知识检索不需要 API。自动规划及生成式报告建议依赖联网、管理员策略和用户授权。评分继续使用内置 BGE。
- 数据保存在 `%LOCALAPPDATA%\SmartResumeDesktop`。不要上传或分享该目录。关闭窗口后可在本机备份整个目录，勿单独移除 instance.bin。该文件受 Windows 当前用户的 DPAPI 保护，不支持直接跨机迁移。
- 服务端版升级前需先备份并应用 [V4 迁移](数据库设计.md)。建议单独设置至少 43 位随机 MODEL_VAULT_SECRET。未设置时使用 JWT_SECRET 作为密钥材料，轮换前需迁移，或让用户重新录入密钥。离线网络模式无法访问外部服务。

## 构建和验证

在全新源码目录用 PowerShell 7 执行。准备 Windows x64、JDK 17、Maven、Node.js、npm、uv、Python 3.11 和 MySQL 8.0.39 x64 安装目录。编译脚本会下载固定摘要的 WebView2 SDK、NSIS 和 BGE，运行前端、Java 与 Python 测试，使用 jlink 裁剪 JRE，生成安装包。独立 Java 集成测试仍需按开发说明使用隔离 MySQL 实例。

```powershell
./deploy/desktop/build.ps1 -MySQLHome 'D:\Program Files\MySQL\MySQL Server 8.0'
python -X utf8 deploy/desktop/smoke.py .local/desk/image
```

桌面版通过 WebView2 运行同一套 Vue 前端，由 Spring 的 desktop 配置提供同源静态资源与 API。MySQL、Java 和 Python 只监听本机回环地址的动态端口。程序退出时先停止服务再关闭数据库，Windows 作业对象负责异常退出后的子进程回收。包内含各运行时许可及 `licenses` 目录，另见[第三方组件](第三方组件.md)。
