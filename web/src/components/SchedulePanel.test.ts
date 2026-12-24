import { flushPromises, mount, RouterLinkStub } from '@vue/test-utils'
import { afterEach, expect, it, vi } from 'vitest'
import SchedulePanel from './SchedulePanel.vue'

afterEach(() => vi.unstubAllGlobals())

it('可保存每小时定时回归并查看下一次时间和最近的报告', async () => {
  const config = {
    enabled: false, frequency: 'daily', hour: 8, minute: 0, environment_id: null,
    next_run_at: null, last_run: { id: 4, passed: 3, total: 4, pass_rate: 75, started_at: null },
  }
  const fetch = vi.fn(async (_url: string, init: RequestInit) => Response.json({
    data: init.method === 'PUT'
      ? { ...config, ...JSON.parse(String(init.body)), next_run_at: '2031-01-01T01:15:00Z' }
      : config,
  }))
  vi.stubGlobal('fetch', fetch)
  const wrapper = mount(SchedulePanel, {
    props: { id: 7, environments: [{ id: 3, name: 'dev' }] },
    global: { stubs: { RouterLink: RouterLinkStub } },
  })
  await flushPromises()
  expect(wrapper.text()).toContain('75%')
  expect(wrapper.getComponent(RouterLinkStub).props('to')).toBe('/reports/7/4')
  await wrapper.get('input[type="checkbox"]').setValue(true)
  await wrapper.get('select[name="frequency"]').setValue('hourly')
  await wrapper.get('input[name="minute"]').setValue(15)
  await wrapper.get('form').trigger('submit')
  await flushPromises()
  expect(fetch.mock.calls[1][0]).toBe('/api/projects/7/schedule')
  expect(JSON.parse(String(fetch.mock.calls[1][1].body))).toEqual({
    enabled: true, environment_id: 3, hour: 8, minute: 15, frequency: 'hourly',
  })
  expect(wrapper.text()).toContain('2031')
  wrapper.unmount()
})
