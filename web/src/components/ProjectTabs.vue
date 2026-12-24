<script setup lang="ts">
defineProps<{ id: number }>()
</script>

<template>
  <div class="project-tabs" aria-label="项目导航">
    <RouterLink :to="'/projects/' + id">环境</RouterLink>
    <RouterLink :to="'/projects/' + id + '/endpoints'">接口</RouterLink>
    <RouterLink :to="'/projects/' + id + '/cases'">用例</RouterLink>
    <RouterLink :to="'/runs/' + id">运行记录</RouterLink>
  </div>
</template>

<style scoped>
.project-tabs { display: flex; gap: 28px; border-bottom: 1px solid var(--line); margin-bottom: 20px; }
.project-tabs a { padding: 0 4px 10px; font-weight: 600; color: var(--muted); }
.project-tabs a:hover, .project-tabs a.router-link-exact-active { color: var(--el-color-primary); }
.project-tabs a.router-link-exact-active { border-bottom: 3px solid currentColor; }
</style>
