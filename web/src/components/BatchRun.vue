<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRouter } from 'vue-router'
import { ElButton, ElDialog, ElInputNumber } from 'element-plus'
import { VideoPlay } from '@element-plus/icons-vue'
import { api, type Environment } from '../api/client'
import { showError } from './actions'

const props = defineProps<{ id: number }>()
const router = useRouter()
const visible = ref(false)
const loading = ref(false)
const running = ref(false)
const environments = ref<Environment[]>([])
const selected = ref<number>()
const target = computed(() => environments.value.find(env => env.id === selected.value))
const concurrency = ref(5)

async function open() {
  loading.value = true
  try {
    environments.value = await api.environments(props.id)
    selected.value = environments.value[0]?.id
    visible.value = true
  } catch (error) {
    showError(error)
  } finally {
    loading.value = false
  }
}

async function run() {
  if (!target.value || running.value || !concurrency.value) return
  running.value = true
  try {
    const report = await api.batch(props.id, target.value.id, concurrency.value)
    visible.value = false
    await router.push(`/reports/${props.id}/${report.id}`)
  } catch (error) {
    showError(error)
  } finally {
    running.value = false
  }
}
</script>

<template>
  <ElButton type="primary" :icon="VideoPlay" :loading="loading" @click="open">批量运行</ElButton>
  <ElDialog v-model="visible" title="批量运行" width="min(460px, 94vw)"
    :close-on-click-modal="false" :show-close="!running" :close-on-press-escape="!running">
    <template v-if="target">
      <label>运行环境
        <select v-model="selected" :disabled="running" aria-label="运行环境">
          <option v-for="env in environments" :key="env.id" :value="env.id">{{ env.name }}</option>
        </select>
      </label>
      <label>并发数
        <ElInputNumber v-model="concurrency" :disabled="running" :min="1" :max="20" :precision="0" />
      </label>
      <p>将向 <strong>{{ target.base_url }}</strong> 发送本项目全部已启用用例的真实请求。</p>
      <div class="form-actions">
        <ElButton :disabled="running" @click="visible = false">取消</ElButton>
        <ElButton type="primary" :loading="running" :disabled="!concurrency" @click="run">
          {{ running ? '运行中…' : '开始运行' }}
        </ElButton>
      </div>
    </template>
    <p v-else>请先在<RouterLink :to="'/projects/' + id" @click="visible = false">项目页</RouterLink>新建环境。</p>
  </ElDialog>
</template>

<style scoped>
label { display: flex; align-items: center; justify-content: space-between; margin: 14px 0; }
select { width: 150px; padding: 7px; border-radius: 6px; border: 1px solid #d7dfea; }
p { padding: 12px; background: #f4f7fc; border-radius: 7px; overflow-wrap: anywhere; }
</style>
