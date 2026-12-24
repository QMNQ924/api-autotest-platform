<script setup lang="ts">
import { ElEmpty } from 'element-plus'
</script>

<template>
  <h1>{{ $route.name }}</h1>
  <ElEmpty :description="`${String($route.name)}功能开发中`">
    <RouterLink to="/projects">返回项目列表</RouterLink>
  </ElEmpty>
</template>
