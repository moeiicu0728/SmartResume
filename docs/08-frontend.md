# 智历 SmartResume 前端设计与演示指南

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

> 让每一份简历，更接近理想岗位。

以下记录为独立原型阶段的界面和操作。默认开发启动已切换到[真实业务服务](10-business.md)。业务演示仅使用本地 Mock。真实身份校验、文件解析、语义评分、Agent、SSE 和管理写操作的验收继续按 [TASKS.md](../TASKS.md) 执行。测试证据见[前端验证记录](09-ui-validation.md)。

![工作台](images/ui/1440-dashboard.png)

## 1. 从本机开始

在项目根目录执行下列命令。前端单独演示只依赖 Node.js 和 npm。

```powershell
npm.cmd --prefix frontend ci
npm.cmd --prefix frontend run dev:mock
```

打开[工作台](http://127.0.0.1:5174/dashboard)。同一时刻只需一个开发服务。如果端口已由本项目占用，直接使用现有入口。需要额外实例时可传 `-- --port 5175`。

|运行方式|进入条件|行为|
|---|---|---|
|`npm.cmd --prefix frontend run dev`|默认关闭演示|无会话时跳转登录页。通过 Java 登录，旧原型仅限显式 dev:mock|
|`npm.cmd --prefix frontend run dev:mock`|显式启用演示|首次打开加载虚构账号，含示例简历、报告和管理端预览。退出后可用快捷入口重新进入|
|`npm.cmd --prefix frontend run build`|默认构建|输出 `frontend/dist`，不加载演示适配器，不提供演示切换。通过同源 Java 接口登录|
|`npm.cmd --prefix frontend run build:mock`|单独演示构建|输出 `frontend/dist-mock`，仅供本机演示。镜像构建仍使用默认构建|
|[系统状态](http://127.0.0.1:5174/status)|所有模式下均可访问|真实访问同源 Java 健康接口。如需 3 项检测正常，按 [README](../README.md) 启动独立 MySQL、FastAPI 和 Java|

**数据范围**　演示数据保存在当前标签页的 `sessionStorage`。刷新后可继续，关闭标签页后不保证保留。普通账号注册后默认没有个人简历、报告、通知或会话，也没有管理员入口。用户菜单可切换账号或退出。演示存储对浏览器使用者可见，请使用虚构资料和测试密码。浏览器内的角色限制只用于验证交互，正式访问授权由 Java 实施。

## 2. 建议演示路径

1. 在工作台打开“我的简历”，切换网格和列表。新建时可选三种模板。演示上传只检查后缀、大小与数量，使用文件名建立空白草稿。不会发送、解析或保存文件正文。
2. 在编辑器修改段落、调整项目顺序，使用 `Ctrl / ⌘ + S` 保存。桌面可同步对照预览，窄屏在“编辑内容”和“查看预览”间切换。“打印 / PDF”使用浏览器打印能力，可在系统对话框选择另存为 PDF。
3. 进入诊断，筛选优先问题，点击“去修改”展开对应段落。首次查看没有记录的版本时，点击“开始诊断”。已有结果按版本显示。
4. 在岗位推荐中筛选、收藏或查看岗位详情。进入匹配，可改用自定义 JD。报告展示环形图、雷达图、加权维度、技能缺口和优化建议。未计分的维度不进入平均值。
5. 从报告进入“一键针对性润色”。核对原文和修改建议，逐条接受、拒绝或撤销。“接受剩余”只处理尚未选择的建议。确认保存后追加版本。若打开的是旧报告，可换到最新版本重新分析。
6. 打开智能求职助手，添加某个简历版本，输入“帮我诊断简历”，再追问“继续详细展开”。可观察工具步骤、分段输出和结果卡，支持中止。移除附件后，下一轮不再读取此前的简历。
7. 在个人设置中保存意向城市和岗位，打开“允许助手参考求职偏好”。模拟助手会优先推荐相关岗位，独立评分保持不变。
8. 切换到内置演示账号，点击“管理端预览”。可切换趋势区间、搜索模块记录、查看详情和返回工作台。统计、模型代号、提示词和调用摘要来自独立示例数据，未开放后台写入。

## 3. 页面与视觉系统

|页面|路径|截图|
|---|---|---|
|登录、注册|`/login`、`/register`|[登录](images/ui/1440-login.png) · [注册](images/ui/1440-register.png)|
|工作台|`/dashboard`|[桌面](images/ui/1440-dashboard.png) · [手机](images/ui/390-dashboard.png)|
|简历库、编辑器|`/resumes`、`/resumes/:id/edit`|[简历库](images/ui/1440-resumes.png) · [编辑器](images/ui/1440-editor.png)|
|诊断与润色|`/diagnosis`、`/polish`|[诊断](images/ui/1440-diagnosis.png) · [对比](images/ui/1440-polish.png) · [手机对比](images/ui/390-polish.png)|
|岗位推荐与匹配|`/jobs`、`/match`、`/match?mode=custom`|[推荐](images/ui/1440-jobs.png) · [匹配](images/ui/1440-match.png)|
|匹配分析报告|`/reports/:id`|[报告](images/ui/1440-report.png) · [手机报告](images/ui/390-report.png)|
|求职助手|`/assistant`、`/assistant?chat=…`|[欢迎页](images/ui/1440-assistant.png) · [手机](images/ui/390-assistant.png) · [诊断结果](images/ui/assistant-result.png) · [推荐结果](images/ui/mobile-chat-result.png)|
|历史记录、个人设置|`/history`、`/settings`|[历史](images/ui/1440-history.png) · [设置](images/ui/1440-settings.png)|
|管理端|`/admin` 及子页面|[概览](images/ui/1440-admin.png)|

管理端子路径为 `users`、`jobs`、`skills`、`templates`、`knowledge`、`models`、`prompts`、`logs` 和 `weights`。报告 ID 随会话生成，从通知、历史记录或分析结果打开。粘贴其他账号的历史链接会进入缺失提示或权限提示。

### 3.1 视觉规范

|用途|取值|规则|
|---|---|---|
|主色|#4F46E5|主按钮、当前导航、重要数字与焦点|
|辅助色|#8B5CF6|智能工具和次级数据|
|背景及表面|#F8FAFC、#FFFFFF|浅底工作区、白色内容区、细描边|
|文字|#0F172A、#64748B|标题和正文、说明与时间|
|圆角|9、15 px，窄屏卡片 13 px|表单与按钮使用小圆角，弹层使用轻阴影|
|图标、动效|Lucide、160–230 ms|结合图标、文本和状态表达变化，遵循减少动效设置|
|布局|固定侧栏和顶栏|980 px 以下使用抽屉导航，编辑器、对比区和会话列表按各自所需空间切换布局|

`Ctrl / ⌘ + K` 打开快速搜索。方向键选项，回车跳转，Esc 关闭。助手使用 Enter 发送和 Shift + Enter 换行。润色新增标绿、删除带红色删除线、修改以紫色标记，同时提供可读标签。窄屏把每段原稿与对应结果上下排列，工具条固定在对比区顶部。

### 3.2 目录职责

- [tokens.css](../frontend/src/styles/tokens.css) 定义颜色、间距、圆角、阴影、尺寸和字体。[ui.css](../frontend/src/styles/ui.css) 统一表单、面板、标签、按钮、焦点与断点。通用组件集中在 [components/ui](../frontend/src/components/ui/)。
- [navigation.ts](../frontend/src/navigation.ts) 和 [router.ts](../frontend/src/router.ts) 管理导航、惰性加载、登录态和演示权限。布局组件管理顶栏、侧栏、通知、帮助与全局搜索。
- 页面通过 [workspace.ts](../frontend/src/stores/workspace.ts) 使用 [PlatformService](../frontend/src/types/platform.ts)。[services/platform.ts](../frontend/src/services/platform.ts) 只在明确启用演示时加载 [mock](../frontend/src/mock/) 目录。页面组件不直接导入固定岗位、报告或账号。
- [services/health.ts](../frontend/src/services/health.ts) 通过 Axios 访问 `/api/v1`。真实业务接入时，按 [接口设计](05-api.md) 实现同源适配器，把异步加载、错误和重试放入 store。正式业务数据由 Spring Boot 写入。浏览器不访问 Python 内部服务。
- [useResumeContext.ts](../frontend/src/composables/useResumeContext.ts) 解析简历、版本、报告与岗位的关联。[useConversation.ts](../frontend/src/composables/useConversation.ts) 管理输入、附件、取消、增量消息和会话切换。[useSvgChart.ts](../frontend/src/composables/useSvgChart.ts) 管理 ECharts 初始化、尺寸变化和销毁。

## 4. 演示计算和正式实现的边界

[本地演示规则](../frontend/src/mock/evaluation.ts) 用字段完整度、措辞和证据生成示例诊断。匹配使用技能集合、项目关键词、按月去重的经历、学历和专业字段。五个维度的默认权重依次为 40%、25%、15%、10%、10%。缺失的岗位条件标为未计分。润色只做措辞、标点或基于原有技能的重排与概括。示例分数用于展示交互，不能用于真实录用判断或论文算法效果评测。正式计算见[评分设计](07-matching.md)。

[演示对话](../frontend/src/mock/chat.ts) 通过异步事件模拟工具开始、完成、增量文本与终态。可以根据本轮问题、上轮话题、明确选择的简历版本和已授权的偏好显示不同内容。没有调用外部模型、Embedding、RAG 或 LangGraph。后续通过 Java SSE 接入[动态 Agent](04-agent.md)，保留取消和错误处理，补充鉴权、断线重连、事件去重及终态查询。

## 5. 品牌图形

[纸飞机标志](../frontend/public/mark.svg) 为本地 SVG。[登录与工作台插画](../frontend/public/brand/flight.webp) 和[演示头像](../frontend/src/mock/avatar.webp) 由内置 ImageGen 生成，使用 FFmpeg 转为 WebP。头像仅由演示适配器引入。以下为按最终画面整理的复现提示词，供后续维护统一风格。

- **纸飞机与山湖**　横向超宽画幅约 3 比 1，面向求职者的现代 SaaS 产品欢迎插画。浅薰衣草色天空，远处冷紫色层叠山峦、湖面和一轮暖白的朝阳。画面上方偏右有一架向右上方飞行的靛蓝折纸飞机，纸面折痕清晰，后方一条纤细的点状弧形轨迹。轻盈安静、留白充足，左侧可叠放深色标题。无文字、无标识、无边框。
- **虚构演示头像**　方形头像插画，年轻成年女性求职者，深色低马尾，微笑，白衬衫搭配蓝紫色针织衫，浅蓝紫色纯色背景。头肩近景，简洁清晰的现代数字插画，五官自然，适合缩小到导航栏圆形头像，居中构图，无文字、无水印。
