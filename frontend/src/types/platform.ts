export interface Profile {
  id: string
  email: string
  displayName: string
  avatar?: string
  role: 'USER' | 'ADMIN'
}
export interface Preferences {
  directions?: string[]
  expectedSalary?: number
  workType?: string
  roles: string[]
  cities: string[]
  writingStyle: string
  memoryEnabled: boolean
  externalAiEnabled: boolean
}

export type TemplateId = 'classic' | 'minimal' | 'modern'
export interface TemplateInfo {
  id: TemplateId
  name: string
  color: string
  description: string
}
export interface Entry {
  type?: 'intern'|'formal'
  id: string
  title: string
  subtitle: string
  from: string
  to: string
  description: string
}
export interface ResumeContent {
  freshGraduate?: boolean
  basics: { name: string; email: string; phone: string; city: string; role: string; summary: string }
  education: { school: string; major: string; degree: string; from: string; to: string }
  skills: string[]
  experiences: Entry[]
  projects: Entry[]
}
export interface ResumeVersion {
  id: string
  no: number
  templateId: TemplateId
  source: '新建' | '编辑' | '润色' | '恢复' | '复制' | '导入草稿'
  createdAt: string
  content: ResumeContent
}
export interface Resume {
  sourceFormat?: string
  id: string
  title: string
  templateId: TemplateId
  updatedAt: string
  versions: ResumeVersion[]
}
export interface Job {
  bossKey?: string
  revision?: number
  id: string
  title: string
  company: string
  mark: string
  color: string
  city: string
  salary: string
  industry: string
  scale: string
  experienceMonths: number
  degree: string
  skills: string[]
  bonus: string[]
  majors: string[]
  description: string
  private?: boolean
}
export interface Dimension {
  name: string
  score: number | null
  weight: number
  required: string
  evidence: string
}
export interface MatchResult {
  job: Job
  score: number
  dimensions: Dimension[]
  matched: string[]
  missing: string[]
  suggestions: string[]
}
interface BaseReport {
  citations?: { title:string; locator:string; score:number; text:string; chunkId:string }[]
  id: string
  resumeId: string
  resumeTitle: string
  versionId: string
  versionNo: number
  createdAt: string
}
export interface MatchReport extends BaseReport, MatchResult {
  comparison?: {keyword:number|null; semantic:number|null}
  lacking?: string[]
  algorithm?: string
  model?: string
  type: 'MATCH'
}
export interface Issue {
  title: string
  level: '优先处理' | '建议优化' | '可选改进'
  location: string
  quote: string
  advice: string
  field: string
}
export interface Diagnosis extends BaseReport {
  type: 'DIAGNOSIS'
  score: number
  metrics: { label: string; score: number }[]
  issues: Issue[]
}
export interface Change {
  id: string
  section: string
  kind: '新增' | '删除' | '修改'
  label: string
  before: string
  after: string
  reason: string
}
export interface PolishReport extends BaseReport {
  verified?: boolean
  warnings?: string[]
  matched?: string[]
  type: 'POLISH'
  changes: Change[]
  style: string
  scope: string
  job?: Job
}
export type Report = MatchReport | Diagnosis | PolishReport
export interface Notification {
  id: string
  title: string
  text: string
  createdAt: string
  read: boolean
  to: string
}
export interface Attachment {
  resumeId: string
  versionId: string
  title: string
  versionNo: number
}
export interface ResultLink {
  label: string
  title: string
  subtitle: string
  to: string
}
export interface ChatMessage {
  summarized?: boolean
  step?: number
  goal?: string
  jobId?: string
  confirmedExport?: boolean
  exportId?: string
  id: string
  role: 'user' | 'assistant'
  text: string
  createdAt: string
  attachment?: Attachment
  steps?: string[]
  result?: ResultLink
  status?: 'running' | 'complete' | 'cancelled' | 'error' | 'waiting'
}
export interface Conversation {
  resumeId?: string
  versionId?: string
  jobId?: string
  taskStatus?: string
  summarized?: boolean
  step?: number
  id: string
  title: string
  updatedAt: string
  messages: ChatMessage[]
}
export type ChatEvent =
  | { type: 'tool_started' | 'tool_finished'; label: string }
  | { type: 'delta'; text: string }
  | { type: 'completed'; result?: ResultLink; exportId?:string; waiting?:boolean; summarized?:boolean; step?:number }

export interface AdminTable {
  title: string
  description: string
  columns: string[]
  rows: string[][]
}
export interface AdminData {
  metrics: { label: string; value: number; trend: number }[]
  visits: { date: string; accounts: number; reports: number }[]
  tables: Record<string, AdminTable>
}
export interface Workspace {
  user: Profile
  preferences: Preferences
  templates: TemplateInfo[]
  resumes: Resume[]
  primaryId: string
  jobs: Job[]
  favorites: string[]
  reports: Report[]
  notifications: Notification[]
  conversations: Conversation[]
  starters: string[]
  admin?: AdminData
}

export type AuthRequest =
  | { type: 'register'; email: string; password: string; displayName: string }
  | { type: 'login'; email: string; password: string }
  | { type: 'demo' }

type VersionTarget = { resumeId: string; versionId: string }
export type Command =
  | { type: 'avatar'; file: File }
  | { type: 'account'; displayName: string; preferences: Preferences }
  | { type: 'read'; id?: string }
  | { type: 'create'; title: string; templateId: TemplateId; file?: File }
  | { type: 'duplicate'; resumeId: string }
  | { type: 'primary'; resumeId: string }
  | { type: 'archive'; resumeId: string }
  | { type: 'rename'; resumeId: string; title: string }
  | ({ type: 'save'; title: string; templateId: TemplateId; content: ResumeContent } & VersionTarget)
  | ({ type: 'restore'; selectedId: string } & VersionTarget)
  | ({ type: 'diagnose' } & VersionTarget)
  | ({ type: 'polish'; jobId?: string; style: string; scope: string } & VersionTarget)
  | { type: 'apply'; reportId: string; accepted: string[] }
  | ({ type: 'match'; jobId: string } & VersionTarget)
  | { type:'removeJob'; jobId:string; revision:number }
  | { type: 'newJob'; jobId?:string; revision?:number; title: string; description: string; company: string }
  | { type: 'favorite'; jobId: string }
  | { type: 'deleteReport'; id: string }
  | { type: 'newChat' }
  | { type: 'deleteChat'; id: string }
  | { type: 'clearContext'; id: string }
  | { type: 'forgetMemory' }
  | { type: 'renameChat'; id: string; title: string }
  | { type: 'append'; id: string; messages: ChatMessage[] }

export interface PlatformService {
  session(): Workspace | null
  refreshResume?(id: string): Promise<Workspace>
  signIn(request: AuthRequest): Promise<Workspace>
  signOut(): void | Promise<void>
  execute(command: Command): Promise<{ workspace: Workspace; id?: string }>
  recommendations(target: VersionTarget): MatchResult[]
  stream(chatId: string, message: ChatMessage, signal: AbortSignal): AsyncIterable<ChatEvent>
}
