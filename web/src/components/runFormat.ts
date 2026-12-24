export const triggers = { manual: '单条', batch: '批量', scheduled: '定时', ci: 'CI' }

export const assertionLabels = {
  status_code: '状态码等于', json_equals: 'JSONPath 等于',
  json_contains: 'JSONPath 包含', duration_lt: '耗时小于 (ms)',
}

export function localTime(value: string | null) {
  return value ? new Date(value).toLocaleString('zh-CN', { hour12: false }) : '—'
}
