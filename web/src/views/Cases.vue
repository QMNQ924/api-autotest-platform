<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { ElButton, ElEmpty } from 'element-plus'
import { api, type Project, type TestCase } from '../api/client'
import { showError } from '../components/actions'
import ProjectTabs from '../components/ProjectTabs.vue'

const props = defineProps<{ id?: string }>()
const projects = ref<Project[]>([])
const project = ref<Project>()
const items = ref<TestCase[]>([])
const loading = ref(true)
const failed = ref(false)

async function load() {
  loading.value = true
  failed.value = false
  try {
    projects.value = await api.projects()
    project.value = props.id ? projects.value.find(item => item.id === Number(props.id)) : projects.value[0]
    if (props.id && !project.value) throw new Error('项目不存在')
    if (project.value) items.value = await api.cases(project.value.id)
  } catch (error) {
    failed.value = true
    showError(error)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function statusCode(item: TestCase) {
  return item.assertions.find(rule => rule.type === 'status_code')?.expected ?? '—'
}
</script>

<template>
  <div v-if="loading" class="hint">正在加载用例…</div>
  <ElEmpty v-else-if="failed" description="用例加载失败"><ElButton @click="load">重试</ElButton></ElEmpty>
  <ElEmpty v-else-if="!project" description="暂无项目"><RouterLink to="/projects">去创建项目</RouterLink></ElEmpty>
  <template v-else>
    <div class="title-line">
      <div><h1>{{ project.name }}</h1><p v-if="project.description">{{ project.description }}</p></div>
      <select aria-label="切换项目" :value="project.id"
        @change="$router.push('/projects/' + ($event.target as HTMLSelectElement).value + '/cases')">
        <option v-for="item in projects" :key="item.id" :value="item.id">{{ item.name }}</option>
      </select>
    </div>
    <ProjectTabs :id="project.id" />
    <div class="panel">
      <div class="toolbar">
        <h2>用例列表 <span class="count">{{ items.length }}</span></h2>
        <RouterLink :to="'/projects/' + project.id + '/endpoints'">查看接口 →</RouterLink>
      </div>
      <ElEmpty v-if="!items.length" description="暂无用例，请先在接口页导入 OpenAPI 文档" />
      <div v-else class="table-wrap">
        <table class="requests">
          <thead><tr><th>方法</th><th>请求路径</th><th>用例名称</th><th>预期状态码</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="item in items" :key="item.id">
              <td><span class="tag method" :class="item.method">{{ item.method }}</span></td>
              <td><code>{{ item.path }}</code></td>
              <td>{{ item.name }}</td>
              <td data-label="预期状态码">{{ statusCode(item) }}</td>
              <td class="actions"><RouterLink :to="'/cases/' + item.id">编辑与运行</RouterLink></td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </template>
</template>

<style scoped>
select { max-width: 46%; border-radius: 7px; padding: 9px; border: 1px solid #d7dfea; color: inherit; }
</style>
