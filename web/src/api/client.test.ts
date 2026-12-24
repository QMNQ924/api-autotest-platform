import { afterEach, expect, it, vi } from 'vitest'
import { api } from './client'

afterEach(() => vi.unstubAllGlobals())

it('发送项目 JSON 并解包响应', async () => {
  const data = { name: '本草行情接口', description: '行情查询' }
  const fetch = vi.fn().mockResolvedValue(Response.json({ data: { ...data, id: 1 } }))
  vi.stubGlobal('fetch', fetch)
  expect(await api.createProject(data)).toEqual({ ...data, id: 1 })
  expect(fetch).toHaveBeenCalledWith('/api/projects', expect.objectContaining({
    method: 'POST', body: JSON.stringify(data), headers: { 'Content-Type': 'application/json' },
  }))
})

it('显示后端返回的错误', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(
    Response.json({ data: null, message: '环境不存在' }, { status: 404 }),
  ))
  await expect(api.deleteEnvironment(3)).rejects.toThrow('环境不存在')
})

it('处理代理非 JSON 错误响应', async () => {
  vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response('Bad Gateway', { status: 502 })))
  await expect(api.projects()).rejects.toThrow('请求失败')
})
