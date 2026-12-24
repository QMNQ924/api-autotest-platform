import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import Report from './Report.vue'

afterEach(() => vi.unstubAllGlobals())

it.each([true, false])('按项目查看历史报告，显示统计和失败快照 failed=%s', async failed => {
  const report = {
    id: 42, project_id: 7, trigger: 'batch', total: 20, passed: failed ? 19 : 20,
    failed: Number(failed), pass_rate: failed ? 95 : 100, avg_ms: 13.5, p95_ms: 32,
    started_at: '2026-12-23T03:10:00Z', duration_ms: 142,
    failures: failed ? [{
      case_id: 13, status_code: 200, duration_ms: 16,
      request_snapshot: { name: '药材列表', method: 'GET', path: '/herbs' },
      assertion_results: [{ type: 'status_code', expected: 404, actual: 200, passed: false }],
      response_snapshot: { body: '{"name":"麦冬"}', truncated: true },
    }] : [],
  }
  const fetch = vi.fn(async (url: string) => Response.json({
    data: url === '/api/projects/7/runs/42' ? report : { id: 7, name: '本草行情' },
  }))
  vi.stubGlobal('fetch', fetch)
  const page = mount(Report, {
    props: { id: '7', runId: '42' }, global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  for (const value of [report.pass_rate + '%', '13.5 ms', '32 ms', '批量']) {
    expect(page.text()).toContain(value)
  }
  expect(page.findAll('details')).toHaveLength(Number(failed))
  if (failed) {
    await page.get('summary').trigger('click')
    for (const value of ['药材列表', '/herbs', '404', '实际值', '200', '麦冬', '已截断']) {
      expect(page.get('details').text()).toContain(value)
    }
  } else {
    expect(page.text()).toContain('全部通过')
  }
  page.unmount()
})
