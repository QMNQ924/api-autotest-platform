<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElButton, ElMessage } from 'element-plus'
import { Close, Plus, VideoPlay } from '@element-plus/icons-vue'
import { api, type Assertion, type CaseDetail, type Environment, type RunResult } from '../api/client'
import PairEditor from '../components/PairEditor.vue'
import { toRecord, toRows, type Pair } from '../components/pairs'

const props = defineProps<{ caseId: string }>()
const labels = {
  status_code: '状态码等于', json_equals: 'JSONPath 等于',
  json_contains: 'JSONPath 包含', duration_lt: '耗时小于 (ms)',
}
type Rule = { type: Assertion['type'], path: string, value: string }
const item = ref<CaseDetail>()
const headers = ref<Pair[]>([])
const query = ref<Pair[]>([])
const body = ref('')
const rules = ref<Rule[]>([])
const environments = ref<Environment[]>([])
const environment = ref<number>()
const target = computed(() => environments.value.find(env => env.id === environment.value))
const timeout = ref(10)
const busy = ref(false)
const error = ref('')
const result = ref<RunResult>()
watch([item, headers, query, body, rules, environment, timeout], () => {
  result.value = undefined
  error.value = ''
}, { deep: true })

onMounted(async () => {
  try {
    const data = await api.getCase(Number(props.caseId))
    environments.value = await api.environments(data.project_id)
    environment.value = environments.value[0]?.id
    item.value = data
    headers.value = toRows(data.headers)
    query.value = toRows(data.query)
    body.value = data.body == null ? '' : JSON.stringify(data.body, null, 2)
    rules.value = data.assertions.map(rule => ({
      type: rule.type, path: rule.path || '', value: JSON.stringify(rule.expected),
    }))
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载用例失败'
  }
})

function parseRule(rule: Rule): Assertion {
  const { type } = rule
  const value = rule.value.trim()
  if (type === 'status_code') {
    if (!/^[1-5]\d{2}$/.test(value)) throw new Error('状态码应为 100 至 599')
    return { type, expected: Number(value) }
  }
  if (type === 'duration_lt') {
    if (!(Number(value) > 0 && Number.isFinite(Number(value)))) throw new Error('请输入正数毫秒值')
    return { type, expected: Number(value) }
  }
  const path = rule.path.trim()
  if (!path || !value) throw new Error('请填写 JSONPath 和期望值')
  let expected: unknown
  try { expected = JSON.parse(value) } catch { expected = value }
  return { type, path, expected }
}

async function save(run: boolean) {
  const data = item.value
  if (!data || busy.value) return
  busy.value = true
  error.value = ''
  result.value = undefined
  try {
    if (!data.name.trim() || !data.path.startsWith('/')) throw new Error('请填写用例名和以 / 开头的路径')
    if (run && (!environment.value || !(timeout.value > 0 && timeout.value <= 120))) {
      throw new Error('请选择环境，并设置 0 到 120 秒之间的正数超时值')
    }
    let payload = null
    try { if (body.value.trim()) payload = JSON.parse(body.value) }
    catch { throw new Error('请求体 JSON 格式错误') }
    await api.updateCase(data.id, {
      name: data.name.trim(), method: data.method, path: data.path,
      headers: toRecord(headers.value, '请求头', true), query: toRecord(query.value, '查询参数'),
      body: payload, assertions: rules.value.map(parseRule),
    })
    if (run) result.value = await api.runCase(data.id, environment.value!, timeout.value)
    else ElMessage.success('用例已保存')
  } catch (e) {
    error.value = e instanceof Error ? e.message : '操作失败'
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div v-if="!item" class="hint">{{ error || '正在加载用例…' }}</div>
  <template v-else>
    <div class="title-line">
      <div>
        <RouterLink :to="'/projects/' + item.project_id + '/cases'">← 用例列表</RouterLink>
        <h1>{{ item.name }}</h1>
      </div>
      <div class="buttons">
        <ElButton class="save" :disabled="busy" @click="save(false)">保存</ElButton>
        <ElButton class="run" type="primary" :icon="VideoPlay" :loading="busy"
          :disabled="!target" @click="save(true)">保存并运行</ElButton>
      </div>
    </div>
    <p v-if="error" class="danger" role="alert">{{ error }}</p>
    <fieldset class="columns" :disabled="busy">
      <section class="panel">
        <h2>请求配置</h2>
        <label>用例名称<input v-model="item.name" maxlength="200" /></label>
        <div class="row">
          <select v-model="item.method" aria-label="请求方法">
            <option v-for="verb in ['GET','POST','PUT','PATCH','DELETE','HEAD','OPTIONS','TRACE']"
              :key="verb">{{ verb }}</option>
          </select>
          <input v-model="item.path" aria-label="请求路径" maxlength="2048" />
        </div>
        <PairEditor v-model="headers" label="请求头" />
        <PairEditor v-model="query" label="查询参数" />
        <label>请求体 · JSON
          <textarea v-model="body" rows="3" spellcheck="false" placeholder="留空表示不发送请求体" />
        </label>
        <div class="rule-title">
          <h2>断言 <span class="count">{{ rules.length }}</span></h2>
          <ElButton class="add-rule" link type="primary" :icon="Plus"
            @click="rules.push({ type: 'status_code', path: '', value: '200' })">添加断言</ElButton>
        </div>
        <div v-for="(rule, index) in rules" :key="index" class="row rule">
          <select v-model="rule.type" aria-label="断言类型">
            <option v-for="(label, key) in labels" :key="key" :value="key">{{ label }}</option>
          </select>
          <input v-if="rule.type.startsWith('json_')" v-model="rule.path" placeholder="$.data" aria-label="JSONPath" />
          <input v-model="rule.value" aria-label="期望值" placeholder="期望值" />
          <ElButton :icon="Close" aria-label="移除断言" @click="rules.splice(index, 1)" />
        </div>
        <p v-if="!rules.length" class="secondary">未设置断言，收到响应即通过。</p>
      </section>
      <div>
        <section class="panel">
          <h2>运行环境</h2>
          <div v-if="target" class="row">
            <select v-model="environment" aria-label="运行环境">
              <option v-for="env in environments" :key="env.id" :value="env.id">{{ env.name }}</option>
            </select>
            <label class="timeout">超时 <input v-model.number="timeout" type="number" min="0.1" max="120" step="0.1" /> 秒</label>
          </div>
          <code v-if="target" class="secondary">{{ target.base_url }}</code>
          <RouterLink v-else :to="'/projects/' + item.project_id">请先创建运行环境 →</RouterLink>
        </section>
        <section v-if="result" class="panel result" aria-live="polite">
          <div class="rule-title">
            <h2>运行结果 <span class="secondary">#{{ result.run_id }}</span></h2>
            <strong :class="result.status">{{ result.status === 'passed' ? '通过' : '失败' }}</strong>
          </div>
          <div class="metrics">
            <div>状态码<b>{{ result.status_code ?? '—' }}</b></div>
            <div>耗时<b>{{ result.duration_ms }} ms</b></div>
            <div>断言通过<b>{{ result.assertion_results.filter(r => r.passed).length }} / {{ result.assertion_results.length }}</b></div>
          </div>
          <p v-if="result.error" class="danger">{{ result.error }}</p>
          <div v-for="(rule, i) in result.assertion_results" :key="i" class="detail">
            <strong :class="rule.passed ? 'passed' : 'failed'">{{ rule.passed ? '通过' : '失败' }}</strong>
            {{ labels[rule.type] }} <code>{{ rule.path }}</code>
            <p>期望值 <code>{{ JSON.stringify(rule.expected) }}</code>　实际值 <code>{{ JSON.stringify(rule.actual) }}</code></p>
            <p v-if="rule.error" class="danger">{{ rule.error }}</p>
          </div>
          <template v-if="result.response_snapshot">
            <h3>响应体预览 <span v-if="result.response_snapshot.truncated" class="secondary">已截断</span></h3>
            <pre>{{ result.response_snapshot.body || '（空响应）' }}</pre>
          </template>
        </section>
        <section v-else class="panel hint">{{ busy ? '正在处理…' : '保存并运行后，在这里查看断言结果和响应体。' }}</section>
      </div>
    </fieldset>
  </template>
</template>

<style scoped>
.columns { display: grid; grid-template-columns: minmax(0, 1.2fr) minmax(0, 1fr); align-items: start; gap: 20px; min-width: 0; border: 0; padding: 0; margin: 0; }
.panel { padding: 22px; min-width: 0; }
.panel + .panel { margin-top: 18px; }
h1 { margin-top: 6px; }
h2 { font-size: 17px; margin-bottom: 14px; }
h3 { font-size: 14px; }
label { display: block; font-weight: 600; }
input, select, textarea { width: 100%; min-width: 0; padding: 8px 10px; color: inherit; background: white; border: 1px solid #d7dfea; border-radius: 7px; font: inherit; font-weight: 400; }
label > input, textarea { margin-top: 7px; }
textarea, code, pre { font-family: Consolas, monospace; }
textarea { resize: vertical; }
.row, .buttons, .rule-title, .timeout { display: flex; align-items: center; gap: 10px; }
.buttons { flex-shrink: 0; gap: 0; }
.row { margin: 12px 0; }
.row select { width: auto; flex-shrink: 0; }
.row:not(.rule) select[aria-label="运行环境"] { flex: 1; }
.timeout { white-space: nowrap; font-weight: 400; }
.timeout input { width: 76px; margin: 0; }
.rule-title { justify-content: space-between; }
.rule-title h2 { margin: 0; }
textarea, .rule:last-child, .detail p { margin-bottom: 0; }
.panel > label + .rule-title { margin-top: 18px; }
.metrics { display: grid; grid-template-columns: repeat(3, 1fr); padding: 14px; margin: 16px 0; background: #f6f8fc; color: var(--muted); border-radius: 8px; font-size: 13px; }
.metrics b { display: block; color: #18263d; font-size: 19px; }
.detail { padding: 14px 0; border-block: 1px solid var(--line); }
.detail + .detail { border-top: 0; }
.detail p { margin-top: 8px; }
.passed, .failed { display: inline-block; border-radius: 6px; padding: 3px 10px; font-size: 13px; margin-right: 5px; }
.passed { color: #08785c; background: #e5f8f2; }
.failed { color: #b93a42; background: #ffedef; }
pre { background: #192941; color: #d8e8fc; padding: 15px; white-space: pre-wrap; max-height: 210px; overflow: auto; border-radius: 8px; margin: 0; }
[role="alert"] { margin-bottom: 12px; }
@media (max-width: 1050px) { .columns { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 640px) {
  .title-line, .rule { flex-wrap: wrap; }
  .panel { padding: 14px; }
  .rule input { flex: 1 1 80px; }
}
</style>
