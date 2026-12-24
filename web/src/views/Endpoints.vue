<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { ElButton, ElDialog, ElEmpty, ElIcon, ElInput } from 'element-plus'
import { CircleCheckFilled, Search, Upload } from '@element-plus/icons-vue'
import { api, type Endpoint, type ImportResult, type Project } from '../api/client'
import { showError } from '../components/actions'
import ProjectTabs from '../components/ProjectTabs.vue'

const props = defineProps<{ id: string }>()
const projectId = Number(props.id)
const project = ref<Project>()
const items = ref<Endpoint[]>([])
const failed = ref(false)
const search = ref('')
const visible = ref(false)
const mode = ref<'url' | 'file'>('url')
const url = ref('')
const file = ref<File>()
const saving = ref(false)
const result = ref<ImportResult>()
const source = computed(() => mode.value === 'url' ? url.value.trim() : file.value)
const filtered = computed(() => {
  const term = search.value.trim().toLowerCase()
  return items.value.filter(item =>
    [item.method, item.path, item.summary].some(field => field.toLowerCase().includes(term)))
})

async function load() {
  failed.value = false
  try {
    const [detail, endpoints] = await Promise.all([api.project(projectId), api.endpoints(projectId)])
    project.value = detail
    items.value = endpoints
  } catch (error) {
    failed.value = true
    showError(error)
  }
}
onMounted(load)

function selectFile(event: Event) {
  file.value = (event.target as HTMLInputElement).files?.[0]
}

async function submit() {
  if (saving.value || !source.value) return
  saving.value = true
  try {
    result.value = await api.importOpenAPI(projectId, source.value)
    visible.value = false
    search.value = ''
    await load()
  } catch (error) {
    showError(error)
  } finally {
    saving.value = false
  }
}
</script>

<template>
  <ElEmpty v-if="failed" description="接口加载失败"><ElButton @click="load">重试</ElButton></ElEmpty>
  <div v-else-if="!project" class="hint">正在加载接口…</div>
  <template v-else>
    <div class="title-line">
      <div><h1>{{ project.name }}</h1><p v-if="project.description">{{ project.description }}</p></div>
      <ElButton class="import" type="primary" :icon="Upload" :disabled="saving"
        @click="file = undefined; visible = true">导入 OpenAPI</ElButton>
    </div>
    <ProjectTabs :id="projectId" />
    <div v-if="result" role="status" class="import-result">
      <ElIcon><CircleCheckFilled /></ElIcon>
      新增 {{ result.created }} 个接口，更新 {{ result.updated }} 个，生成 {{ result.cases_created }} 条用例
      <RouterLink :to="'/projects/' + id + '/cases'">查看用例 →</RouterLink>
    </div>
    <div class="panel">
      <div class="toolbar">
        <h2>接口列表 <span class="count">{{ filtered.length }}</span></h2>
        <ElInput v-model="search" :prefix-icon="Search" clearable placeholder="搜索方法、路径或摘要" />
      </div>
      <ElEmpty v-if="!filtered.length" :description="items.length ? '未找到匹配的接口' : '导入 OpenAPI 文档，自动生成接口和默认用例'" />
      <div v-else class="table-wrap">
        <table class="requests">
          <thead><tr><th>方法</th><th>请求路径</th><th>摘要</th><th>来源</th></tr></thead>
          <tbody>
            <tr v-for="item in filtered" :key="item.id">
              <td><span class="tag method" :class="item.method">{{ item.method }}</span></td>
              <td><code>{{ item.path }}</code></td>
              <td>{{ item.summary || item.operation_id || '—' }}</td>
              <td class="secondary" data-label="来源">{{ item.source === 'url' ? 'URL' : 'JSON' }}</td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </template>
  <ElDialog v-model="visible" title="导入 OpenAPI" width="min(500px, 94vw)" destroy-on-close
    :close-on-click-modal="false" :show-close="!saving" :close-on-press-escape="!saving">
    <form @submit.prevent="submit">
      <div class="modes">
        <ElButton :type="mode === 'url' ? 'primary' : 'default'" :disabled="saving" @click="mode = 'url'; file = undefined">URL 地址</ElButton>
        <ElButton class="file-mode" :type="mode === 'file' ? 'primary' : 'default'" :disabled="saving"
          @click="mode = 'file'">上传文件</ElButton>
      </div>
      <ElInput v-if="mode === 'url'" v-model="url" type="url" :disabled="saving" aria-label="文档地址"
        placeholder="http://127.0.0.1:8001/openapi.json" />
      <input v-else type="file" aria-label="JSON 文件" accept=".json,application/json"
        :disabled="saving" @change="selectFile" />
      <p class="secondary">支持 OpenAPI 3.x JSON 文档，最大 5 MiB。重复导入将保留已有用例。</p>
      <div class="form-actions">
        <ElButton :disabled="saving" @click="visible = false">取消</ElButton>
        <ElButton type="primary" native-type="submit" :loading="saving" :disabled="!source">开始导入</ElButton>
      </div>
    </form>
  </ElDialog>
</template>

<style scoped>
.modes { margin-bottom: 18px; }
form p { margin: 12px 0 22px; }
input[type=file] { width: 100%; }
.import-result {
  display: flex; align-items: center; gap: 8px; flex-wrap: wrap; margin-bottom: 16px;
  color: #08785c; background: #e5f8f2; border-radius: 8px; padding: 12px 16px;
}
.import-result a { margin-left: auto; }
</style>
