import { defineStore } from 'pinia'
import { api, type Project, type ProjectInput } from '../api/client'

export const useProjects = defineStore('projects', {
  state: () => ({ items: [] as Project[], search: '' }),
  getters: {
    filtered(state) {
      const query = state.search.trim().toLowerCase()
      return state.items.filter(item => item.name.toLowerCase().includes(query))
    },
  },
  actions: {
    async load() {
      this.items = await api.projects()
    },
    async save(data: ProjectInput, id?: number) {
      if (id === undefined) {
        this.items.unshift(await api.createProject(data))
      } else {
        const updated = await api.updateProject(id, data)
        this.items = this.items.map(item => item.id === id ? updated : item)
      }
      this.search = ''
    },
    async remove(id: number) {
      await api.deleteProject(id)
      this.items = this.items.filter(item => item.id !== id)
    },
  },
})
