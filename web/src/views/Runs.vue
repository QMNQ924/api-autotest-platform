<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElButton, ElEmpty } from 'element-plus'
import { api, type Project, type RunSummary } from '../api/client'
import { showError } from '../components/actions'
import BatchRun from '../components/BatchRun.vue'
import ProjectTabs from '../components/ProjectTabs.vue'
import PassTrend from '../components/PassTrend.vue'
import { localTime, triggers } from '../components/runFormat'

const props = defineProps<{ id?: string }>()
const projects = ref<Project[]>([])
const project = ref<Project>()
const runs = ref<RunSummary[]>([])
const batches = computed(() => runs.value.filter(row => row.trigger === 'batch').slice(0, 20).reverse())
const loading = ref(true)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    projects.value = await api.projects()
    project.value = props.id ? projects.value.find(item => item.id === Number(props.id)) : projects.value[0]
    if (props.id && !project.value) throw new Error('项目不存在')
    if (project.value) runs.value = await api.runs(project.value.id)
  } catch (error) {
    failed.value = true
    showError(error)
  } finally {
    loading.value = false
  }
}
onMounted(load)
</script>

<template>
  <div v-if="loading" class="hint">正在加载运行记录…</div>
  <ElEmpty v-else-if="failed" description="运行记录加载失败"><ElButton @click="load">重试</ElButton></ElEmpty>
  <ElEmpty v-else-if="!project" description="暂无项目"><RouterLink to="/projects">去创建项目</RouterLink></ElEmpty>
  <template v-else>
    <div class="title-line">
      <h1>{{ project.name }}</h1>
      <select aria-label="切换项目" :value="project.id"
        @change="$router.push('/runs/' + ($event.target as HTMLSelectElement).value)">
        <option v-for="item in projects" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
      <BatchRun :id="project.id" />
    </div>
    <ProjectTabs :id="project.id" />
    <div v-if="batches.length" class="panel trend">
      <div class="toolbar"><h2>通过率趋势</h2><span class="secondary">最近 {{ batches.length }} 次批量运行</span></div>
      <PassTrend :runs="batches" />
    </div>
    <div class="panel">
      <div class="toolbar"><h2>运行记录 <span class="count">{{ runs.length }}</span></h2></div>
      <ElEmpty v-if="!runs.length" description="暂无记录，运行用例后可在这里查看报告" />
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th>运行编号</th><th>开始时间</th><th>方式</th><th>通过 / 总数</th><th>通过率</th><th>总耗时</th><th>报告</th></tr></thead>
          <tbody>
            <tr v-for="row in runs" :key="row.id">
              <td>#{{ row.id }}</td>
              <td class="date">{{ localTime(row.started_at) }}</td>
              <td>{{ triggers[row.trigger] }}</td>
              <td data-label="通过 / 总数">{{ row.passed }} / {{ row.total }}</td>
              <td data-label="通过率"><span class="tag" :class="{ warn: row.failed }">{{ row.pass_rate }}%</span></td>
              <td data-label="总耗时">{{ row.duration_ms }} ms</td>
              <td class="actions"><RouterLink :to="`/reports/${project.id}/${row.id}`">查看报告 →</RouterLink></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </template>
</template>

<style scoped>
.title-line { flex-wrap: wrap; }
h1 { margin-right: auto; }
select { padding: 10px; max-width: 48%; border: 1px solid #d7dfea; border-radius: 7px; color: inherit; }
.trend { margin-bottom: 20px; }
.warn { color: #b53b47; background: #fff0f1; }
td { padding-block: 12px; }
@media (max-width: 640px) { h1 { width: 100%; } td { padding-block: 4px; } }
</style>
