<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import {
  ElButton, ElDialog, ElEmpty, ElForm, ElFormItem, ElInput, ElMessage,
} from 'element-plus'
import { Plus } from '@element-plus/icons-vue'
import { api, type Environment, type Project } from '../api/client'
import { confirmDelete, showError } from '../components/actions'
import PairEditor from '../components/PairEditor.vue'
import BatchRun from '../components/BatchRun.vue'
import SchedulePanel from '../components/SchedulePanel.vue'
import ProjectTabs from '../components/ProjectTabs.vue'
import { toRecord, toRows, type Pair } from '../components/pairs'

const id = Number(useRoute().params.id)
const project = ref<Project>()
const items = ref<Environment[]>([])
const failed = ref(false)
const visible = ref(false)
const saving = ref(false)
const editing = ref<number>()
const name = ref('')
const baseUrl = ref('')
const headers = ref<Pair[]>([])
const variables = ref<Pair[]>([])

async function load() {
  failed.value = false
  try {
    const [detail, environments] = await Promise.all([api.project(id), api.environments(id)])
    project.value = detail
    items.value = environments
  } catch (error) {
    failed.value = true
    showError(error)
  }
}
onMounted(load)

function open(env?: Environment) {
  editing.value = env?.id
  name.value = env?.name ?? ''
  baseUrl.value = env?.base_url ?? ''
  headers.value = toRows(env?.headers)
  variables.value = toRows(env?.variables)
  visible.value = true
}

async function save() {
  if (saving.value || !name.value.trim() || !baseUrl.value.trim()) return
  saving.value = true
  try {
    const data = {
      name: name.value.trim(),
      base_url: baseUrl.value.trim(),
      headers: toRecord(headers.value, '请求头', true),
      variables: toRecord(variables.value, '变量'),
    }
    if (editing.value) {
      const updated = await api.updateEnvironment(editing.value, data)
      items.value = items.value.map(item => item.id === updated.id ? updated : item)
    } else {
      items.value.push(await api.createEnvironment(id, data))
    }
    visible.value = false
    ElMessage.success('环境已保存')
  } catch (error) {
    showError(error)
  } finally {
    saving.value = false
  }
}

function remove(env: Environment) {
  confirmDelete(`确认删除环境「${env.name}」及其请求头和变量？`, async () => {
    await api.deleteEnvironment(env.id)
    items.value = items.value.filter(item => item.id !== env.id)
  })
}
</script>

<template>
  <ElEmpty v-if="failed" description="无法加载项目"><ElButton @click="load">重试</ElButton></ElEmpty>
  <div v-else-if="!project" class="hint">正在加载项目…</div>
  <template v-else>
    <div class="title-line">
      <div>
        <h1>{{ project.name }}</h1>
        <p v-if="project.description">{{ project.description }}</p>
      </div>
      <div class="controls">
        <ElButton :icon="Plus" @click="open()">新建环境</ElButton>
        <BatchRun :id="id" />
      </div>
    </div>
    <ProjectTabs :id="id" />
    <SchedulePanel :id="id" :environments="items" />
    <div class="panel">
      <div class="toolbar"><h2>环境管理 <span class="count">{{ items.length }}</span></h2></div>
      <ElEmpty v-if="!items.length" description="暂无环境，请新建环境" />
      <div v-else class="table-wrap">
        <table>
          <thead><tr><th>环境名称</th><th>基础地址</th><th>请求头</th><th>变量</th><th>操作</th></tr></thead>
          <tbody>
            <tr v-for="env in items" :key="env.id">
              <td><span class="tag">{{ env.name }}</span></td>
              <td>{{ env.base_url }}</td>
              <td data-label="请求头">{{ Object.keys(env.headers).length }} 项</td>
              <td data-label="变量">{{ Object.keys(env.variables).length }} 项</td>
              <td class="actions">
                <button @click="open(env)">编辑</button>
                <button class="danger" @click="remove(env)">删除</button>
              </td>
            </tr>
          </tbody>
        </table>
      </div>
    </div>
  </template>
  <ElDialog v-model="visible" :title="editing ? '编辑环境' : '新建环境'" width="min(560px, 94vw)"
    :close-on-click-modal="false" :show-close="!saving" :close-on-press-escape="!saving">
    <ElForm label-position="top" @submit.prevent="save">
      <ElFormItem label="环境名称" required>
        <ElInput v-model="name" maxlength="100" placeholder="例如 dev" />
      </ElFormItem>
      <ElFormItem label="基础地址（base_url）" required>
        <ElInput v-model="baseUrl" maxlength="2048" placeholder="https://example.com/api" />
      </ElFormItem>
      <PairEditor v-model="headers" label="请求头" />
      <PairEditor v-model="variables" label="变量" />
      <div class="form-actions">
        <ElButton :disabled="saving" @click="visible = false">取消</ElButton>
        <ElButton type="primary" native-type="submit" :loading="saving"
          :disabled="!name.trim() || !baseUrl.trim()">保存</ElButton>
      </div>
    </ElForm>
  </ElDialog>
</template>

<style scoped>
.controls { display: flex; gap: 10px; }
@media (max-width: 640px) { .title-line { flex-wrap: wrap; } }
</style>
