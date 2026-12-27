# 13 岗位排序实验与验证记录

> 此文档保留项目设计与阶段验证记录。1.0.0 的实现范围、测试结果和未完成项见[系统测试报告](系统测试报告.md)。

## 1. 复现入口

从仓库根目录运行。首次准备本地权重需要联网，评估过程不访问外部模型、业务数据库或用户简历。

~~~powershell
uv sync --directory ai-service --locked --python 3.11
python -X utf8 deploy/scripts/fetch_embedding.py
Set-Location ai-service
uv run --locked python -X utf8 evaluate.py experiments/synthetic-example.json --kind synthetic --k 2
~~~

测试样本为[原创模拟 JSON](../ai-service/experiments/synthetic-example.json)。可选参数 --output ../.local/synthetic-trial01.json 保存完整输出，文件必须尚不存在。省略输出路径会把完整 JSON 打印到控制台。已保存的[模拟结果](synthetic-matching-k2.json)包含逐查询得分、排序、模型文件 SHA-256、输入 SHA-256、词典摘要、运行时版本、算法版本、截止月份和配置。

## 2. 人工标注输入规范

每个独立 JSON 文件表示一个数据集，一份简历作为一个查询，所有岗位构成共同候选池。真实数据请在仓库外或受忽略的 .local 目录内单独保存。真实简历须有授权，事先移除姓名、学校、企业、联系方式等身份标识。不得把模拟样本混入真实数据，亦不得直接更改模拟文件的来源声明冒充真实样本。

|字段|约定|
|---|---|
|kind|synthetic 表示模拟，human 表示真实人工标注。与命令行 --kind 强制一致|
|dataset_id|匿名数据集名称和版本|
|annotation_protocol|标注规范、来源范围、人数、分歧裁决和授权记录编号，不放个人信息|
|as_of|固定的 YYYY-MM，禁止按运行日期浮动|
|dictionary|技能规范名至别名数组。如 Java 对应 JDK，JavaScript 对应 JS|
|resumes|键为匿名查询 ID。值含 skills、basics.summary、education.degree、education.major、projects、experiences、freshGraduate。项目提供 description，工作经历提供 type、from、to、description|
|jobs|每项含唯一的正整数字符串 id 和 title。建议显式填写 skills、bonus、responsibilities、degree、majors、experienceMonths、acceptsInternship、description|
|labels|第一层键覆盖所有查询，第二层键覆盖全部岗位 ID，值为 0–3 的整数。拒绝重复键、缺失标签、多余候选、非整数与越界标签|

人工数据准备好后，可从 ai-service 目录运行以下命令。命令展示输入约定，本阶段没有真实标注文件。

~~~powershell
uv run --locked python -X utf8 evaluate.py ../.local/human-study.json --kind human --k 5 --threshold 2 --output ../.local/human-study-k5.json
~~~

脚本要求输出文件前缀与来源一致且不覆盖旧文件。程序能核对格式与声明，数据真实性和授权仍由研究者负责。数据集规模不够时必须降低 K 或扩大候选池。

建议至少两名标注者独立评估同一对材料，先看实际岗位要求，不看算法结果。0 表示不相关，1 表示弱相关，2 表示具有可迁移的核心经验，3 表示主要要求有直接证据。记录分歧和仲裁过程。人工标注不得从模型打分反推。按求职者隔离调参与测试集合，固定候选、词典、权重和 K 后再运行测试集。论文中应报告数据来源、规模、标注一致性、类别分布、分层结果和局限。

## 3. 评价指标

三个方法使用相同标签矩阵。对每个查询，按两位小数得分降序排序，无法评分的岗位放末尾，同分按数值岗位 ID 升序排列。$1\leq K\leq N$。令 $g_i$ 为第 $i$ 个推荐岗位的人工等级，$t$ 为二元相关阈值，默认 1，可选 1、2、3。令 $r_i=\mathbf{1}[g_i\geq t]$。

$$
P@K=\frac{\sum_{i=1}^K r_i}{K}, \qquad
R@K=\frac{\sum_{i=1}^K r_i}{\sum_{i=1}^N r_i}
$$

$$
DCG@K=\sum_{i=1}^K\frac{2^{g_i}-1}{\log_2(i+1)},\qquad
NDCG@K=\frac{DCG@K}{IDCG@K}
$$

IDCG 是将全部候选按真实等级降序排列的理想累计增益。NDCG 使用原始等级，二元阈值只影响 Precision 和 Recall。没有相关岗位时 Precision 为 0，Recall 记 null。理想增益为 0 时 NDCG 记 null。按查询做宏平均，分别排除各指标的 null，结果中的 queries 是实际参与平均的查询数。不把缺失标注视作负样本。

## 4. 模拟运行记录

**以下数值来自程序对原创模拟材料的实际运行，仅验证计算与输出，不能用作真实推荐效果或算法优越性的证据。**

2026-12-27 在 Windows 本机运行。3 份模拟简历、5 个模拟岗位、15 个等级标签，K 为 2，阈值为 1。使用本地 BGE 量化模型和默认融合权重。表中数值保留四位，未舍入结果见[原始输出](synthetic-matching-k2.json)。

|方法|Precision@2|Recall@2|NDCG@2|有效查询数|
|---|---:|---:|---:|---:|
|关键词|0.5000|0.3889|0.5484|3|
|语义|1.0000|0.8889|0.9527|3|
|多维融合|1.0000|0.8889|0.9527|3|

两次独立运行输出的文件哈希相同。把模拟文件配上 --kind human 后命令拒绝运行。三条查询不足以做统计推断。同一台机器可复现不代表不同处理器、推理库或模型版本必然逐位相同。

## 5. 集成验证

- 在 ai-service 下执行 uv sync --locked、uv run --locked ruff check app tests evaluate.py 和 uv run --locked pytest -q。51 项通过。[新增测试](../ai-service/tests/test_matching.py)覆盖别名、否定、零向量、无要求、缺证据、分项、四舍五入、日期交叠、实习、应届、专业类、模型故障、排序指标、标签完整性与内部鉴权。
- deploy/scripts/test_business.py 在独立 MySQL 8 临时库运行 Maven clean verify。17 项通过。Java 集成测试替换 AI 客户端，另行验证真实服务。复用现有 agent_runs、analysis_reports、job_skills、matching_policies，未新增数据库迁移。
- frontend 下运行 npm ci、npm test、npm run build。29 项通过，类型检查和打包成功。Chrome 使用真实登录测试简历与岗位选择、键盘提交、三法得分、雷达图、技能差距、历史回看和跳转助手。1330 和 390 像素视口通过，未捕获页面异常或 HTTP 错误。
- 真实业务接口向 FastAPI 发送同一组合成材料，关键词 50.00，语义 74.18，融合 69.84。五维依次为 66.67、78.68、50、100、60。Agent 本地指定 match 目标通过 SSE 返回同一融合分。已验证其他账号无法使用该私有数据或删除报告，历史结果与生成结果一致。测试后已删除临时报告、归档临时岗位与简历。
- dev.py smoke 共 9 项通过，docker compose config --quiet 通过。未启动容器、未进行压力测试、未开展真实数据集实验。
