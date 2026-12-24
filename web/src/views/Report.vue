<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElButton, ElEmpty } from 'element-plus'
import { api, type Project, type RunReport } from '../api/client'
import { showError } from '../components/actions'
import { assertionLabels, localTime, triggers } from '../components/runFormat'

const props = defineProps<{ id: string, runId: string }>()
const project = ref<Project>()
const report = ref<RunReport>()
const failed = ref(false)

async function load() {
  failed.value = false
  try {
    const id = Number(props.id)
    const [info, data] = await Promise.all([api.project(id), api.report(id, Number(props.runId))])
    project.value = info
    report.value = data
  } catch (error) {
    failed.value = true
    showError(error)
  }
}
onMounted(load)
</script>

<template>
  <ElEmpty v-if="failed" description="报告加载失败"><ElButton @click="load">重试</ElButton></ElEmpty>
  <div v-else-if="!report" class="hint">正在加载报告…</div>
  <template v-else>
    <div class="title-line">
      <div>
        <h1>{{ project?.name }} · 运行报告 <span>#{{ report.id }}</span></h1>
        <p>{{ triggers[report.trigger] }}运行　·　{{ localTime(report.started_at) }}　·　环境 {{ report.environment_id ? '#' + report.environment_id : '已删除' }}</p>
      </div>
      <RouterLink :to="'/runs/' + id">查看运行记录 →</RouterLink>
    </div>
    <div class="panel metrics">
      <div class="rate">通过率 <strong>{{ report.pass_rate }}%</strong>
        <div class="track"><div :style="{ width: report.pass_rate + '%' }"></div></div>
      </div>
      <div>用例总数<b>{{ report.total }}</b></div>
      <div>通过<b class="ok">{{ report.passed }}</b></div>
      <div>失败<b :class="{ danger: report.failed }">{{ report.failed }}</b></div>
      <div>平均耗时<b>{{ report.avg_ms }} ms</b></div>
      <div>P95 耗时<b>{{ report.p95_ms }} ms</b></div>
      <div>运行总耗时<b>{{ report.duration_ms }} ms</b></div>
    </div>
    <div class="panel">
      <div class="toolbar"><h2>失败用例 <span class="count">{{ report.failed }}</span></h2></div>
      <p v-if="!report.failed" class="ok success">全部通过</p>
      <details v-for="(item, i) in report.failures" :key="i">
        <summary>
          <span class="tag method" :class="item.request_snapshot?.method">{{ item.request_snapshot?.method }}</span>
          <code>{{ item.request_snapshot?.path }}</code>
          <span class="secondary">{{ item.request_snapshot?.name }}</span>
          <span class="reason">{{ item.error || '断言失败' }}</span>
        </summary>
        <div class="body">
          <div class="meta">
            <strong>{{ item.status_code ? 'HTTP ' + item.status_code : '未收到响应' }}　·　{{ item.duration_ms }} ms</strong>
            <RouterLink v-if="item.case_id" :to="'/cases/' + item.case_id">编辑用例 #{{ item.case_id }} →</RouterLink>
          </div>
          <div v-for="(rule, index) in item.assertion_results" :key="index" class="rule">
            <b :class="rule.passed ? 'ok' : 'danger'">{{ rule.passed ? '通过' : '失败' }}</b>
            <span>{{ assertionLabels[rule.type] }} {{ rule.path }}</span>
            <span>期望值 <code>{{ JSON.stringify(rule.expected) }}</code></span>
            <span>实际值 <code>{{ JSON.stringify(rule.actual) }}</code></span>
            <span v-if="rule.error" class="danger">{{ rule.error }}</span>
          </div>
          <template v-if="item.response_snapshot">
            响应预览 <span v-if="item.response_snapshot.truncated" class="secondary">（已截断）</span>
            <pre>{{ item.response_snapshot.body || '空响应体' }}</pre>
          </template>
        </div>
      </details>
    </div>
  </template>
</template>

<style scoped>
.title-line { flex-wrap: wrap; }
h1 span { color: var(--muted); font-weight: 400; }
.metrics { display: grid; grid-template-columns: 1.5fr repeat(3, .8fr) repeat(3, 1.15fr); align-items: center;
  gap: 16px; margin-bottom: 22px; padding: 22px 24px; color: var(--muted); font-size: 13px; }
.metrics b, .rate strong { display: block; font-size: 21px; color: #18263d; font-variant-numeric: tabular-nums; }
.metrics b { margin-top: 7px; }
.rate { padding-right: 22px; border-right: 1px solid var(--line); }
.rate strong { color: var(--el-color-primary); font-size: 34px; }
.track { background: #f9c4ca; height: 6px; overflow: hidden; border-radius: 3px; }
.track div { height: 100%; background: #13ab85; }
.ok, .metrics .ok { color: #08785c; }
.reason, .metrics .danger { color: #bf3d48; }
.success { padding: 0 24px 24px; }
details { border-top: 1px solid var(--line); }
summary { padding: 14px 24px; cursor: pointer; }
summary:hover, details[open] summary { background: #f7f9fc; }
summary span { margin-left: 12px; }
.reason { float: right; }
.body { padding: 16px 24px; }
.meta, .rule { display: flex; gap: 16px; flex-wrap: wrap; }
.meta { justify-content: space-between; }
.rule { margin: 12px 0; padding: 10px 0; border-bottom: 1px solid var(--line); }
pre { margin: 8px 0 0; padding: 14px; color: #d7e6ff; background: #18263d; white-space: pre-wrap;
  overflow: auto; max-height: 200px; border-radius: 7px; font: 13px/1.6 Consolas, monospace; }
@media (max-width: 1180px) {
  .metrics { grid-template-columns: repeat(3, 1fr); }
  .rate { grid-column: 1 / -1; padding: 0; border: 0; }
  .reason { float: none; display: block; margin: 4px 0; }
}
@media (max-width: 640px) {
  .metrics { padding: 14px; gap: 10px; }
  .metrics b { font-size: 16px; }
  summary, .body { padding: 14px; }
  summary .secondary { display: block; margin-left: 0; }
}
</style>
