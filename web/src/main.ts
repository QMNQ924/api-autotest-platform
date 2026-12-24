import { createApp } from 'vue'
import { createPinia } from 'pinia'
import { createRouter, createWebHistory } from 'vue-router'
import 'element-plus/dist/index.css'
import './styles/main.css'
import App from './App.vue'
import Projects from './views/Projects.vue'
import Environments from './views/Environments.vue'
import Endpoints from './views/Endpoints.vue'
import Cases from './views/Cases.vue'
import CaseEditor from './views/CaseEditor.vue'
import Placeholder from './views/Placeholder.vue'

const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/', redirect: '/projects' },
    { path: '/projects', component: Projects, name: '项目列表' },
    { path: '/projects/:id(\\d+)', component: Environments, name: '环境管理' },
    { path: '/projects/:id(\\d+)/endpoints', component: Endpoints, props: true, name: '接口' },
    { path: '/projects/:id(\\d+)/cases', component: Cases, props: true, name: '项目用例' },
    { path: '/cases', component: Cases, name: '用例' },
    { path: '/cases/:caseId(\\d+)', component: CaseEditor, props: true, name: '编辑用例' },
    { path: '/runs', component: Placeholder, name: '运行记录' },
    { path: '/reports', component: Placeholder, name: '报告' },
    { path: '/:pathMatch(.*)*', redirect: '/projects' },
  ],
})

createApp(App).use(createPinia()).use(router).mount('#app')
