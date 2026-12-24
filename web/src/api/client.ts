export interface ProjectInput {
  name: string
  description: string
}

export interface Project extends ProjectInput {
  id: number
  created_at: string
  environment_names: string[]
}

export interface EnvironmentInput {
  name: string
  base_url: string
  headers: Record<string, string>
  variables: Record<string, string>
}

export interface Environment extends EnvironmentInput {
  id: number
  project_id: number
}

export interface Endpoint {
  id: number
  method: string
  path: string
  summary: string
  operation_id: string
  source: 'url' | 'file'
}

export interface TestCase {
  id: number
  name: string
  method: string
  path: string
  assertions: Assertion[]
  enabled: boolean
}

export interface Assertion {
  type: 'status_code' | 'json_equals' | 'json_contains' | 'duration_lt'
  path?: string
  expected: unknown
}

export interface CaseInput extends Omit<TestCase, 'id' | 'enabled'> {
  headers: Record<string, string>
  query: Record<string, string>
  body: unknown
}

export interface CaseDetail extends CaseInput {
  id: number
  project_id: number
}

export interface RunResult {
  run_id: number
  status: 'passed' | 'failed'
  duration_ms: number
  status_code: number | null
  error: string | null
  assertion_results: (Assertion & { actual: unknown, passed: boolean, error?: string })[]
  response_snapshot: { body: string, truncated: boolean } | null
}

export interface RunSummary {
  id: number
  project_id: number
  environment_id: number | null
  trigger: 'manual' | 'batch' | 'scheduled' | 'ci'
  started_at: string | null
  total: number
  passed: number
  failed: number
  pass_rate: number
  duration_ms: number | null
}

export interface ScheduleInput {
  enabled: boolean
  frequency: 'daily' | 'hourly'
  hour: number
  minute: number
  environment_id: number
}

export interface Schedule extends Omit<ScheduleInput, 'environment_id'> {
  environment_id: number | null
  next_run_at: string | null
  last_run: RunSummary | null
}

export interface RunReport extends RunSummary {
  avg_ms: number
  p95_ms: number
  failures: (RunResult & {
    case_id: number | null
    request_snapshot: { name?: string, method: string, path: string } | null
  })[]
}

export interface ImportResult {
  created: number
  updated: number
  cases_created: number
}

export async function request<T>(path: string, method = 'GET', data?: unknown, timeoutMs = 15000): Promise<T> {
  let response: Response
  const multipart = data instanceof FormData
  try {
    response = await fetch('/api' + path, {
      method,
      headers: data === undefined || multipart ? {} : { 'Content-Type': 'application/json' },
      body: multipart ? data : JSON.stringify(data),
      signal: AbortSignal.timeout(timeoutMs),
    })
  } catch {
    throw new Error('无法连接 API 服务，请检查网络后重试')
  }
  const result = await response.json().catch(() => null)
  if (!response.ok) throw new Error(result?.message || '请求失败，请稍后重试')
  if (!result || typeof result !== 'object' || !('data' in result)) {
    throw new Error('API 响应格式有误')
  }
  return result.data
}

export const api = {
  health: () => request<{ status: string }>('/health'),
  projects: () => request<Project[]>('/projects'),
  schedule: (id: number) => request<Schedule>(`/projects/${id}/schedule`),
  saveSchedule: (id: number, data: ScheduleInput) =>
    request<Schedule>(`/projects/${id}/schedule`, 'PUT', data),
  runs: (id: number) => request<RunSummary[]>(`/projects/${id}/runs`),
  report: (id: number, runId: number) => request<RunReport>(`/projects/${id}/runs/${runId}`),
  batch: (id: number, environment_id: number, concurrency: number) =>
    request<RunReport>(`/projects/${id}/runs`, 'POST', { environment_id, concurrency }, 600000),
  endpoints: (id: number) => request<Endpoint[]>(`/projects/${id}/endpoints`),
  cases: (id: number) => request<TestCase[]>(`/projects/${id}/cases`),
  getCase: (id: number) => request<CaseDetail>(`/cases/${id}`),
  updateCase: (id: number, data: CaseInput) => request<CaseDetail>(`/cases/${id}`, 'PUT', data),
  runCase: (id: number, environment_id: number, timeout: number) =>
    request<RunResult>(`/cases/${id}/run`, 'POST', { environment_id, timeout }, Math.ceil(timeout * 1000) + 5000),
  importOpenAPI(id: number, source: string | File) {
    const path = `/projects/${id}/openapi-import`
    if (typeof source === 'string') return request<ImportResult>(path, 'POST', { url: source })
    const data = new FormData()
    data.append('file', source)
    return request<ImportResult>(path, 'POST', data)
  },
  project: (id: number) => request<Project>(`/projects/${id}`),
  createProject: (data: ProjectInput) => request<Project>('/projects', 'POST', data),
  updateProject: (id: number, data: ProjectInput) => request<Project>(`/projects/${id}`, 'PUT', data),
  deleteProject: (id: number) => request<null>(`/projects/${id}`, 'DELETE'),
  environments: (id: number) => request<Environment[]>(`/projects/${id}/environments`),
  createEnvironment: (id: number, data: EnvironmentInput) =>
    request<Environment>(`/projects/${id}/environments`, 'POST', data),
  updateEnvironment: (id: number, data: EnvironmentInput) =>
    request<Environment>(`/environments/${id}`, 'PUT', data),
  deleteEnvironment: (id: number) => request<null>(`/environments/${id}`, 'DELETE'),
}
