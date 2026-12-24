import { ElMessage, ElMessageBox } from 'element-plus'

export function showError(error: unknown) {
  ElMessage.error(error instanceof Error ? error.message : '操作失败，请稍后重试')
}

export async function confirmDelete(message: string, remove: () => Promise<void>) {
  try {
    await ElMessageBox.confirm(message, '确认删除', {
      confirmButtonText: '删除',
      cancelButtonText: '取消',
      confirmButtonClass: 'el-button--danger',
      type: 'warning',
    })
  } catch {
    return
  }
  try {
    await remove()
    ElMessage.success('已删除')
  } catch (error) {
    showError(error)
  }
}
