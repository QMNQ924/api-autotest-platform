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
  assertions: { type: string, expected: unknown }[]
  enabled: boolean
}

export interface ImportResult {
  created: number
  updated: number
  cases_created: number
}

export async function request<T>(path: string, method = 'GET', data?: unknown): Promise<T> {
  let response: Response
  const multipart = data instanceof FormData
  try {
    response = await fetch('/api' + path, {
      method,
      headers: data === undefined || multipart ? {} : { 'Content-Type': 'application/json' },
      body: multipart ? data : JSON.stringify(data),
      signal: AbortSignal.timeout(15000),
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
  endpoints: (id: number) => request<Endpoint[]>(`/projects/${id}/endpoints`),
  cases: (id: number) => request<TestCase[]>(`/projects/${id}/cases`),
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
