export type Pair = { key: string; value: string }

export function toRows(data: Record<string, string> = {}): Pair[] {
  return Object.entries(data).map(([key, value]) => ({ key, value }))
}

export function toRecord(rows: Pair[], label: string, ignoreCase = false) {
  const seen = new Set<string>()
  const entries: [string, string][] = []
  for (const row of rows) {
    const key = row.key.trim()
    if (!key && !row.value) continue
    if (!key) throw new Error(`${label}的键名不能为空`)
    const normalized = ignoreCase ? key.toLowerCase() : key
    if (seen.has(normalized)) throw new Error(`${label}的键名重复：${key}`)
    seen.add(normalized)
    entries.push([key, row.value])
  }
  return Object.fromEntries(entries)
}
