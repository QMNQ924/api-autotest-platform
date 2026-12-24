<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import { ElButton, ElMessage } from 'element-plus'
import { api, type Environment, type Schedule, type ScheduleInput } from '../api/client'
import { showError } from './actions'

const props = defineProps<{ id: number, environments: Pick<Environment, 'id' | 'name'>[] }>()
const saved = ref<Schedule>()
const form = ref<ScheduleInput>()
const last = computed(() => saved.value?.last_run)
const busy = ref(false)
const clock = new Intl.DateTimeFormat('zh-CN', {
  timeZone: 'Asia/Shanghai', dateStyle: 'medium', timeStyle: 'short', hour12: false,
})

function apply(value: Schedule) {
  saved.value = value
  form.value = {
    enabled: value.enabled, frequency: value.frequency, hour: value.hour, minute: value.minute,
    environment_id: value.environment_id ?? props.environments[0]?.id ?? 0,
  }
}

async function load() {
  busy.value = true
  try {
    apply(await api.schedule(props.id))
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}
onMounted(load)
watch(() => props.environments.map(env => env.id), ids => {
  if (form.value && (!ids.includes(form.value.environment_id)
    || (saved.value?.environment_id && !ids.includes(saved.value.environment_id)))) load()
})

async function save() {
  if (busy.value || !form.value?.environment_id) return
  busy.value = true
  try {
    apply(await api.saveSchedule(props.id, form.value))
    ElMessage.success('定时配置已保存')
  } catch (error) {
    showError(error)
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <section class="panel schedule">
    <div class="toolbar">
      <h2>定时回归 <span v-if="saved" :class="saved.enabled ? 'tag' : 'count'">
        {{ saved.enabled ? '已开启' : '未开启' }}</span></h2>
      <span class="secondary">北京时间 UTC+8</span>
      <button :disabled="busy" @click="load">刷新</button>
    </div>
    <form v-if="form && environments.length" @submit.prevent="save">
      <fieldset :disabled="busy">
        <label class="switch"><input v-model="form.enabled" type="checkbox" />启用定时</label>
        <label>目标环境
          <select v-model="form.environment_id" name="environment" required>
            <option v-for="env in environments" :key="env.id" :value="env.id">{{ env.name }}</option>
          </select>
        </label>
        <label>运行频率
          <select v-model="form.frequency" name="frequency">
            <option value="daily">每天</option><option value="hourly">每小时</option>
          </select>
        </label>
        <label v-show="form.frequency === 'daily'">小时
          <input v-model.number="form.hour" type="number" name="hour" min="0" max="23" required />
        </label>
        <label>分钟
          <input v-model.number="form.minute" type="number" name="minute" min="0" max="59" required />
        </label>
        <ElButton type="primary" native-type="submit" :loading="busy">保存配置</ElButton>
      </fieldset>
      <p class="secondary">开启后将按时向目标环境发送全部已启用用例的真实请求。</p>
    </form>
    <p v-else-if="!environments.length" class="secondary">新建环境后可配置定时回归。</p>
    <p v-else class="secondary">{{ busy ? '正在读取配置…' : '读取失败，请刷新重试' }}</p>
    <div class="summary">
      <div><span>下次运行</span>{{ saved?.next_run_at ? clock.format(new Date(saved.next_run_at)) : '—' }}</div>
      <div><span>最近定时运行</span>
        <RouterLink v-if="last" :class="{ danger: last.failed }" :to="'/reports/' + id + '/' + last.id">
          {{ last.started_at ? clock.format(new Date(last.started_at)) : '' }}
          · {{ last.passed }}/{{ last.total }} 通过（{{ last.pass_rate }}%） →
        </RouterLink>
        <template v-else>暂无记录</template>
      </div>
    </div>
  </section>
</template>

<style scoped>
.schedule { margin-bottom: 20px; }
.tag { margin-left: 6px; font-family: inherit; }
fieldset, .summary { display: flex; align-items: center; flex-wrap: wrap; gap: 16px 24px; }
fieldset { margin: 0; border: 0; padding: 0 24px; align-items: end; }
label { display: grid; gap: 6px; font-size: 13px; color: #52617a; }
select, input[type=number] {
  color: #18263d; border: 1px solid #d7dfea; border-radius: 6px; background: white;
  height: 36px; padding: 0 10px; font-size: 14px; width: 80px;
}
select { width: 130px; }
.switch { display: flex; align-items: center; height: 36px; cursor: pointer; }
input[type=checkbox] { accent-color: var(--el-color-primary); width: 16px; height: 16px; margin: 0; }
.el-button { height: 36px; margin-left: auto; }
p { padding: 14px 24px 18px; }
.summary { padding: 14px 24px; background: #f7f9fc; border-top: 1px solid var(--line); gap: 8px 40px; }
.summary span { color: var(--muted); margin-right: 12px; font-size: 13px; }
@media (max-width: 640px) {
  fieldset, p, .summary { padding-inline: 14px; }
  .switch { width: 100%; height: auto; }
  fieldset { gap: 12px; }
  select { width: 116px; }
}
</style>
