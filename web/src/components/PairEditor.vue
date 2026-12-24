<script setup lang="ts">
import { ElButton, ElInput } from 'element-plus'
import { Close, Plus } from '@element-plus/icons-vue'
import type { Pair } from './pairs'

defineProps<{ label: string }>()
const rows = defineModel<Pair[]>({ required: true })

function update(index: number, changes: Partial<Pair>) {
  rows.value = rows.value.map((row, i) => i === index ? { ...row, ...changes } : row)
}
</script>

<template>
  <section class="pairs">
    <div>
      <strong>{{ label }}</strong>
      <ElButton link type="primary" :icon="Plus" @click="rows = [...rows, { key: '', value: '' }]">
        添加{{ label }}
      </ElButton>
    </div>
    <div v-for="(row, index) in rows" :key="index">
      <ElInput :model-value="row.key" placeholder="键名" :aria-label="label + '键名'"
        @update:model-value="update(index, { key: $event })" />
      <ElInput :model-value="row.value" placeholder="值" :aria-label="label + '值'"
        @update:model-value="update(index, { value: $event })" />
      <ElButton :icon="Close" :aria-label="'移除' + label"
        @click="rows = rows.filter((_, i) => i !== index)" />
    </div>
  </section>
</template>
