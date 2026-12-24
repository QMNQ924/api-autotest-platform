<script setup lang="ts">
import { onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { ElIcon } from 'element-plus'
import { Folder, Tickets, Timer, DataAnalysis, ArrowRight, Menu } from '@element-plus/icons-vue'
import { api } from './api/client'

const route = useRoute()
const navigation = [
  { to: '/projects', icon: Folder, title: '项目列表' },
  { to: '/cases', icon: Tickets, title: '用例' },
  { to: '/runs', icon: Timer, title: '运行记录' },
  { to: '/reports', icon: DataAnalysis, title: '报告' },
]
const status = ref('检测中')
async function checkHealth() {
  status.value = '检测中'
  try {
    status.value = (await api.health()).status === 'ok' ? '已连接' : '异常'
  } catch {
    status.value = '连接失败'
  }
}
onMounted(checkHealth)
</script>

<template>
  <div class="shell">
    <aside>
      <RouterLink to="/projects" class="brand">
        <img src="/logo.svg" width="35" height="38" alt="" />
        <span>API Pilot</span>
      </RouterLink>
      <div class="nav-label">测试工作台</div>
      <nav>
        <RouterLink v-for="item in navigation" :key="item.to" :to="item.to"
          :class="{ selected: route.path.startsWith(item.to) }">
          <ElIcon><component :is="item.icon" /></ElIcon>{{ item.title }}
        </RouterLink>
      </nav>
      <div class="version">接口自动化测试平台 <span>v0.1</span></div>
    </aside>
    <section class="workspace">
      <header>
        <ElIcon><Menu /></ElIcon> 工作台 <ElIcon><ArrowRight /></ElIcon>
        <template v-if="route.params.id">
          <RouterLink to="/projects">项目列表</RouterLink><ElIcon><ArrowRight /></ElIcon>
        </template>
        <strong>{{ route.name }}</strong>
        <button class="health" :class="{ online: status === '已连接' }"
          title="重新检查服务连接" @click="checkHealth">
          <i></i> API {{ status }}
        </button>
      </header>
      <main><RouterView :key="route.path" /></main>
    </section>
  </div>
</template>
