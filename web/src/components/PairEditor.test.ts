import { mount } from '@vue/test-utils'
import { expect, it } from 'vitest'
import PairEditor from './PairEditor.vue'
import { toRecord, toRows, type Pair } from './pairs'

it('添加、修改和移除键值行', async () => {
  const editor = mount(PairEditor, {
    props: {
      modelValue: [],
      label: '变量',
      'onUpdate:modelValue': (rows: Pair[]) => editor.setProps({ modelValue: rows }),
    },
  })
  await editor.get('button').trigger('click')
  const [key, value] = editor.findAll('input')
  await key.setValue('market')
  await value.setValue('成都')
  expect(editor.props('modelValue')).toEqual([{ key: 'market', value: '成都' }])
  await editor.get('[aria-label="移除变量"]').trigger('click')
  expect(editor.props('modelValue')).toEqual([])
})

it('拒绝空键和重复请求头，保留大小写不同的变量', () => {
  const rows = toRows({ Accept: 'json', accept: 'text' })
  expect(() => toRecord(rows, '请求头', true)).toThrow('重复')
  expect(toRecord(rows, '变量')).toEqual({ Accept: 'json', accept: 'text' })
  expect(() => toRecord([{ key: ' ', value: '1' }], '变量')).toThrow('不能为空')
})
