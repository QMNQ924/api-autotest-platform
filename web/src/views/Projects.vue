<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'
import {
  ElButton, ElDialog, ElEmpty, ElForm, ElFormItem, ElIcon, ElInput, ElMessage,
} from 'element-plus'
import { FolderOpened, Plus, Search, Refresh } from '@element-plus/icons-vue'
import type { Project } from '../api/client'
import { confirmDelete, showError } from '../components/actions'
import { useProjects } from '../stores/projects'

const store = useProjects()
const loading = ref(true)
const failed = ref(false)
const visible = ref(false)
const saving = ref(false)
const editing = ref<number>()
const form = reactive({ name: '', description: '' })
const dateFormat = new Intl.DateTimeFormat('zh-CN', {
  year: 'numeric', month: '2-digit', day: '2-digit', hour: '2-digit', minute: '2-digit',
})

async function load() {
  loading.value = true
  failed.value = false
  try {
    await store.load()
  } catch (error) {
    failed.value = true
    showError(error)
  } finally {
    loading.value = false
  }
}
onMounted(load)

function open(project?: Project) {
  editing.value = project?.id
  form.name = project?.name ?? ''
  form.description = project?.description ?? ''
  visible.value = true
}

async function save() {
  if (saving.value || !form.name.trim()) return
  saving.value = true
  try {
    await store.save({ name: form.name.trim(), description: form.description.trim() }, editing.value)
    visible.value = false
    ElMessage.success(editing.value ? '项目已更新' : '项目已创建')
  } catch (error) {
    showError(error)
  } finally {
    saving.value = false
  }
}

function remove(project: Project) {
  confirmDelete(`删除「${project.name}」及其环境、用例和运行记录？此操作无法撤销。`,
    () => store.remove(project.id))
}
</script>

<template>
  <div class="title-line">
    <div>
      <h1>项目列表</h1>
      <p>管理接口测试项目及其运行环境</p>
    </div>
    <ElButton type="primary" :icon="Plus" :disabled="loading || failed" @click="open()">新建项目</ElButton>
  </div>
  <div class="panel">
    <div class="toolbar">
      <h2>全部项目 <span class="count">{{ store.items.length }}</span></h2>
      <ElInput v-model="store.search" :prefix-icon="Search" clearable placeholder="搜索项目名称" />
      <ElButton :icon="Refresh" aria-label="刷新项目" title="刷新项目" :loading="loading" @click="load" />
    </div>
    <div v-if="loading" class="hint">正在加载项目…</div>
    <ElEmpty v-else-if="failed" description="项目加载失败"><ElButton @click="load">重试</ElButton></ElEmpty>
    <ElEmpty v-else-if="!store.filtered.length" :description="store.search ? '未找到匹配的项目' : '暂无项目，请新建项目'" />
    <div v-else class="table-wrap">
      <table>
        <thead><tr><th>项目信息</th><th>环境</th><th>创建时间</th><th>操作</th></tr></thead>
        <tbody>
          <tr v-for="item in store.filtered" :key="item.id">
            <td>
              <RouterLink :to="`/projects/${item.id}`" class="project">
                <ElIcon class="tile"><FolderOpened /></ElIcon>
                <div><strong>{{ item.name }}</strong><p v-if="item.description">{{ item.description }}</p></div>
              </RouterLink>
            </td>
            <td>
              <span v-if="!item.environment_names.length" class="secondary">未配置</span>
              <span v-for="name in item.environment_names" :key="name" class="tag">{{ name }}</span>
            </td>
            <td class="date" data-label="创建时间">{{ dateFormat.format(new Date(item.created_at)) }}</td>
            <td class="actions">
              <RouterLink :to="`/projects/${item.id}/endpoints`">接口</RouterLink>
              <RouterLink :to="`/projects/${item.id}`">环境管理</RouterLink>
              <button @click="open(item)">编辑</button>
              <button class="danger" @click="remove(item)">删除</button>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>

  <ElDialog v-model="visible" :title="editing ? '编辑项目' : '新建项目'" width="min(480px, 94vw)"
    :close-on-click-modal="false" :show-close="!saving" :close-on-press-escape="!saving">
    <ElForm label-position="top" @submit.prevent="save">
      <ElFormItem label="项目名称" required>
        <ElInput v-model="form.name" maxlength="100" placeholder="请输入项目名称" />
      </ElFormItem>
      <ElFormItem label="项目描述">
        <ElInput v-model="form.description" type="textarea" :rows="4" maxlength="2000" placeholder="简要描述测试范围（选填）" />
      </ElFormItem>
      <div class="form-actions">
        <ElButton :disabled="saving" @click="visible = false">取消</ElButton>
        <ElButton type="primary" native-type="submit" :loading="saving" :disabled="!form.name.trim()">保存</ElButton>
      </div>
    </ElForm>
  </ElDialog>
</template>
