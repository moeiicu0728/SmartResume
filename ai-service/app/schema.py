"""内部调用契约。资源范围只来自经过认证的 Java 快照。"""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings


class ModelSettings(BaseSettings):
    model_config = ConfigDict(hide_input_in_errors=True)
    agent_mode: Literal["real", "mock"] = "real"
    llm_base_url: str = ""
    llm_api_key: SecretStr = SecretStr("")
    llm_model: str = ""
    embedding_base_url: str = ""
    embedding_api_key: SecretStr = SecretStr("")
    embedding_model: str = ""
    rag_model_dir: str = "../.local/bge-small-zh"
    chroma_dir: str = "../.local/chroma"
    chunk_size: int = Field(360, ge=64, le=480)
    chunk_overlap: int = Field(60, ge=0, le=479)
    top_k: int = Field(4, ge=1, le=10)
    similarity_threshold: float = Field(0.54, ge=0, le=1)

    @model_validator(mode="after")
    def chunk_bounds(self):
        if self.chunk_overlap >= self.chunk_size:
            raise ValueError("重叠必须小于分块大小")
        return self


class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True, validate_assignment=True)


Id = Annotated[str, Field(pattern=r"^[1-9]\d{0,18}$")]
ToolName = Literal[
    "parse_resume",
    "extract_skills",
    "diagnose_resume",
    "search_jobs",
    "match_job",
    "analyze_skill_gap",
    "retrieve_knowledge",
    "polish_resume",
    "verify_resume",
    "compare_resume",
    "export_resume",
]
Intent = Literal[
    "parse",
    "skills",
    "diagnose",
    "search",
    "recommend",
    "match",
    "gap",
    "knowledge",
    "polish",
    "compare",
    "export",
    "clarify",
]
Status = Literal["RUNNING", "WAITING_INPUT", "SUCCEEDED", "FAILED", "CANCELLED"]


class Job(Data):
    id: Id
    title: str = Field(max_length=128)
    city: str = ""
    salary: str = Field("", max_length=48)
    description: str = Field(default="", max_length=20000)
    skills: list[str] = Field(default_factory=list, max_length=100)
    bonus: list[str] = Field(default_factory=list, max_length=100)
    responsibilities: list[str] | None = Field(default=None, max_length=50)
    acceptsInternship: bool | None = None
    degree: str = ""
    experienceMonths: int = Field(default=0, ge=0)
    majors: list[str] = []
    revision: int = Field(default=1, gt=0)


class Turn(Data):
    question: str = Field(max_length=240)
    answer: str = Field(default="", max_length=200)


class TaskMemory(Data):
    turns: list[Turn] = Field(default_factory=list, max_length=4)
    summary: str = Field(default="", max_length=600)
    intent: Intent | None = None
    status: Status = "RUNNING"
    plan: list[ToolName] = Field(default_factory=list, max_length=10)
    step: int = Field(default=0, ge=0, le=10)
    tools: list[Annotated[str, Field(max_length=120)]] = Field(default_factory=list, max_length=10)
    resume_id: Id | None = None
    version_id: Id | None = None
    job_id: Id | None = None


class SavedCheckpoint(Data):
    thread_id: str = Field(pattern=r"^[1-9]\d{0,18}:[1-9]\d{0,18}$")
    id: str = Field(pattern=r"^[a-f0-9-]{36}$")
    ts: str = Field(max_length=64)
    version: int = Field(ge=1)
    memory: TaskMemory


class RuntimePolicy(Data):
    # 仅从 Spring 已发布的配置取得，模型和浏览器不能指定地址、密钥或放宽预算。
    enabled: bool = True
    timeout_seconds: int = Field(default=15, ge=1, le=15)
    max_tokens: int = Field(default=400, ge=128, le=512)
    prompts: dict[
        Literal["intent_router", "planner", "agent", "knowledge"],
        Annotated[str, Field(min_length=1, max_length=400)],
    ] = Field(default_factory=dict)


class Scope(Data):
    policy: RuntimePolicy = Field(default_factory=RuntimePolicy)
    user_id: Id
    session_id: Id
    messages: list[Annotated[str, Field(min_length=1, max_length=4000)]] = Field(
        min_length=1, max_length=7
    )
    goal: Intent | None = None
    resume_id: Id | None = None
    version_id: Id | None = None
    resume: dict | None = None
    previous: dict | None = None
    file: str | None = Field(default=None, max_length=13981016, repr=False)
    format: Literal["PDF", "DOCX"] | None = None
    job_id: Id | None = None
    jobs: list[Job] = Field(default_factory=list, max_length=51)
    dictionary: dict[str, list[str]] = Field(default_factory=dict, max_length=2000)
    preferences: dict = {}
    persist_memory: bool = False
    checkpoint: SavedCheckpoint | None = Field(None, repr=False)
    knowledge: list[Annotated[str, Field(pattern=r"^[0-9a-f-]{36}$")]] = Field(
        default_factory=list, max_length=5000
    )
    allowed_tools: frozenset[ToolName]
    external: bool = False
    template: Literal["classic", "minimal", "modern"] = "classic"
    confirmed_export: bool = False
    as_of: str | None = Field(default=None, pattern=r"^\d{4}-(0[1-9]|1[0-2])$")
    weights: dict[str, float] | None = None
    max_tools: int = Field(default=10, ge=1, le=10)

    @model_validator(mode="after")
    def scope(self):
        if self.checkpoint and self.checkpoint.thread_id != f"{self.user_id}:{self.session_id}":
            raise ValueError("检查点归属不匹配")
        if self.job_id and not any(j.id == self.job_id for j in self.jobs):
            raise ValueError("岗位未授权")
        if (self.resume is not None or self.previous is not None or self.file) and not (
            self.resume_id and self.version_id
        ):
            raise ValueError("缺少简历版本")
        if bool(self.file) != bool(self.format):
            raise ValueError("文件类型缺失")
        return self


class PersonalChat(Data):
    # 只允许预设地址，密钥不进入图状态和检查点。
    provider: Literal["DEEPSEEK", "OPENAI", "QWEN", "SILICONFLOW"]
    model: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_./:-]{0,127}$")
    apiKey: SecretStr = Field(repr=False, exclude=True, min_length=8, max_length=512)

    def settings(self, cfg: ModelSettings):
        endpoints = {
            "DEEPSEEK": "https://api.deepseek.com",
            "OPENAI": "https://api.openai.com/v1",
            "QWEN": "https://dashscope.aliyuncs.com/compatible-mode/v1",
            "SILICONFLOW": "https://api.siliconflow.cn/v1",
        }
        return cfg.model_copy(
            update={
                "llm_model": self.model,
                "llm_base_url": endpoints[self.provider],
                "llm_api_key": self.apiKey,
            }
        )


class RequestBody(Data):
    personal: PersonalChat | None = Field(default=None, exclude=True, repr=False)
    runId: Id
    input: Scope


class Classification(Data):
    intent: Intent


class Plan(Data):
    steps: list[ToolName] = Field(max_length=8)


class Action(Data):
    tool: ToolName | Literal["finish", "ask"]
    args: dict = {}


class Result(Data):
    name: ToolName
    status: Literal["ok", "failed", "denied"]
    summary: str = Field(max_length=600)
    data: dict = {}
    duration_ms: int = Field(default=0, ge=0)


class Review(Data):
    passed: bool
    issues: list[str] = []


class AgentState(Data):
    memory: TaskMemory = Field(default_factory=TaskMemory)
    user_id: Id
    session_id: Id
    messages: list[str]
    resume_id: Id | None = None
    job_id: Id | None = None
    user_intent: Intent | None = None
    task_plan: list[ToolName] = []
    current_step: int = Field(default=0, ge=0, le=10)
    action: Action | None = None
    tool_results: list[Result] = []
    resume_data: dict | None = None
    match_result: list[dict] = []
    polish_result: dict | None = None
    review_result: Review | None = None
    retry_count: int = Field(default=0, ge=0, le=2)
    execution_status: Status = "RUNNING"
    final_answer: str = ""
    seen: list[str] = []

    def result(self, name):
        return next(
            (r.data for r in reversed(self.tool_results) if r.name == name and r.status == "ok"),
            None,
        )


class Halt(Exception):
    """仅传递固定的、可公开的安全提示。"""
