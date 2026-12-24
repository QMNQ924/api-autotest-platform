import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import Endpoints from './Endpoints.vue'
import Cases from './Cases.vue'

const project = { id: 7, name: '本草行情' }
const endpoint = { id: 9, method: 'GET', path: '/herbs', summary: '药材列表' }

afterEach(() => vi.unstubAllGlobals())

async function renderPage() {
  let imported = false
  const fetch = vi.fn(async (url: string, init: RequestInit) => {
    if (url === '/api/projects/7/openapi-import' && init.method === 'POST') {
      imported = true
      return Response.json({ data: { created: 1, updated: 0, cases_created: 1 } })
    }
    return Response.json({ data: url.endsWith('/endpoints') ? (imported ? [endpoint] : []) : project })
  })
  vi.stubGlobal('fetch', fetch)
  const page = mount(Endpoints, {
    props: { id: '7' }, global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  await page.get('button.import').trigger('click')
  await flushPromises()
  return { page, fetch }
}

it('从 URL 导入后显示统计、接口和可搜索的摘要', async () => {
  const { page, fetch } = await renderPage()
  const url = 'http://127.0.0.1:8001/openapi.json'
  await page.get('input[type="url"]').setValue(url)
  await page.get('form').trigger('submit')
  await flushPromises()
  expect(fetch).toHaveBeenCalledWith('/api/projects/7/openapi-import',
    expect.objectContaining({ method: 'POST', body: JSON.stringify({ url }) }))
  expect(page.text()).toContain('新增 1 个接口，更新 0 个，生成 1 条用例')
  expect(page.get('tbody').text()).toContain('GET')
  expect(page.get('tbody').text()).toContain('/herbs')
  const search = page.get('input[placeholder*="搜索"]')
  await search.setValue('post')
  expect(page.find('tbody').exists()).toBe(false)
  await search.setValue('药材')
  expect(page.get('tbody').text()).toContain('药材列表')
  page.unmount()
})

it('上传 JSON 文件，浏览器自动设置 multipart 边界', async () => {
  const { page, fetch } = await renderPage()
  await page.get('button.file-mode').trigger('click')
  const file = new File(['{}'], 'demo.json', { type: 'application/json' })
  const input = page.get('input[type="file"]')
  Object.defineProperty(input.element, 'files', { value: [file] })
  await input.trigger('change')
  await page.get('form').trigger('submit')
  await flushPromises()
  const [, request] = fetch.mock.calls.find(([url]) => url.endsWith('/openapi-import'))!
  expect(request.headers).toEqual({})
  expect((request.body as FormData).get('file')).toBe(file)
  expect(page.text()).toContain('药材列表')
  page.unmount()
})

it('用例页展示所属项目、请求路径及默认状态码断言', async () => {
  vi.stubGlobal('fetch', async (path: string) => Response.json({
    data: path.endsWith('/cases')
      ? [{ ...endpoint, name: '查询药材', assertions: [{ type: 'status_code', expected: 200 }] }]
      : [project],
  }))
  const page = mount(Cases, {
    props: { id: '7' }, global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  expect(page.text()).toContain('本草行情')
  expect(page.text()).toContain('查询药材')
  expect(page.text()).toContain('/herbs')
  expect(page.text()).toContain('200')
  page.unmount()
})
