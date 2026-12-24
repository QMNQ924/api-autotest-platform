import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import CaseEditor from './CaseEditor.vue'

afterEach(() => vi.unstubAllGlobals())

async function render(passed = false) {
  const item = {
    id: 3, project_id: 7, name: '行情', method: 'GET', path: '/prices',
    headers: { Accept: 'application/json' }, query: {}, body: null,
    assertions: [{ type: 'status_code', expected: 200 }],
  }
  const fetch = vi.fn(async (url: string, init: RequestInit) => {
    if (url.endsWith('/environments')) return Response.json({ data: [
      { id: 8, name: 'dev', base_url: 'http://localhost:8001' },
      { id: 9, name: 'test', base_url: 'http://localhost:8002' },
    ] })
    if (url.endsWith('/run')) return Response.json({ data: {
      status: passed ? 'passed' : 'failed', duration_ms: 12, status_code: 200, run_id: 42,
      assertion_results: [{ type: 'status_code', expected: passed ? 200 : 404, actual: 200, passed }],
      response_snapshot: { body: '{"name":"麦冬"}', truncated: true },
    } })
    return Response.json({ data: init.method === 'PUT' ? JSON.parse(String(init.body)) : item })
  })
  vi.stubGlobal('fetch', fetch)
  const page = mount(CaseEditor, {
    props: { caseId: '3' }, global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  return { page, fetch }
}

it('保存请求字段，新增 JSONPath 断言并删除默认断言', async () => {
  const { page, fetch } = await render()
  await page.get('[aria-label="请求方法"]').setValue('POST')
  await page.get('[aria-label="请求路径"]').setValue('/list')
  await page.get('[aria-label="请求头值"]').setValue('text/plain')
  await page.get('textarea').setValue('{"city":"{{city}}"}')
  await page.get('button.add-rule').trigger('click')
  await page.get('[aria-label="移除断言"]').trigger('click')
  await page.get('[aria-label="断言类型"]').setValue('json_equals')
  await page.get('[aria-label="JSONPath"]').setValue('$.price')
  await page.get('[aria-label="期望值"]').setValue('12')
  await page.get('button.save').trigger('click')
  await flushPromises()
  const [url, req] = fetch.mock.calls.find(([, init]) => init.method === 'PUT')!
  expect(url).toBe('/api/cases/3')
  expect(JSON.parse(String(req.body))).toMatchObject({
    method: 'POST', path: '/list', headers: { Accept: 'text/plain' }, body: { city: '{{city}}' },
    assertions: [{ type: 'json_equals', path: '$.price', expected: 12 }],
  })
  page.unmount()
})

it.each([false, true])('保存后在所选环境运行并展示明细 passed=%s', async passed => {
  const { page, fetch } = await render(passed)
  await page.get('[aria-label="运行环境"]').setValue(9)
  if (!passed) await page.get('[aria-label="期望值"]').setValue('404')
  await page.get('button.run').trigger('click')
  await flushPromises()
  expect(fetch.mock.calls.slice(-2).map(([url]) => url)).toEqual(['/api/cases/3', '/api/cases/3/run'])
  expect(JSON.parse(String(fetch.mock.calls.at(-1)![1].body))).toEqual({ environment_id: 9, timeout: 10 })
  const output = page.get('.result').text()
  for (const value of [passed ? '通过' : '失败', '12 ms', '200', '麦冬', '已截断', '实际值']) {
    expect(output).toContain(value)
  }
  if (!passed) expect(output).toContain('404')
  page.unmount()
})

it('无效 JSON 不会保存或发请求', async () => {
  const { page, fetch } = await render()
  await page.get('textarea').setValue('{')
  await page.get('button.run').trigger('click')
  await flushPromises()
  expect(fetch.mock.calls.every(([, init]) => init.method === 'GET')).toBe(true)
  expect(page.text()).toContain('JSON 格式')
  page.unmount()
})
