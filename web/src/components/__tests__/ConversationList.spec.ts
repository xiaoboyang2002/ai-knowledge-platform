import { describe, expect, it, vi } from 'vitest'
import { mount } from '@vue/test-utils'
import ConversationList from '../ConversationList.vue'
import type { Conversation } from '../../types'

function conv(over: Partial<Conversation> = {}): Conversation {
  return {
    id: 'c1',
    title: 'FastAPI 问答',
    model: 'qwen3.5:9b',
    use_kb: false,
    created_at: '2026-01-01T00:00:00',
    updated_at: '2026-01-01T00:00:00',
    message_count: 2,
    ...over,
  }
}

const conversations = [
  conv(),
  conv({ id: 'c2', title: 'RAG 原理', use_kb: true, message_count: 4 }),
]

function mountList() {
  return mount(ConversationList, {
    props: { conversations, activeId: 'c1', open: false },
  })
}

describe('ConversationList', () => {
  it('渲染标题、消息数与知识库标记', () => {
    const wrapper = mountList()
    const items = wrapper.findAll('.conv-item')
    expect(items).toHaveLength(2)
    expect(items[0].text()).toContain('FastAPI 问答')
    expect(items[0].text()).toContain('对话 · 2 条')
    expect(items[1].text()).toContain('知识库 · 4 条')
    expect(items[0].classes()).toContain('active')
  })

  it('搜索按标题过滤，空结果给出提示，清空后恢复', async () => {
    const wrapper = mountList()
    const input = wrapper.get('.search-box input')

    await input.setValue('RAG')
    expect(wrapper.findAll('.conv-item')).toHaveLength(1)
    expect(wrapper.get('.conv-item').text()).toContain('RAG 原理')

    await input.setValue('不存在的会话')
    expect(wrapper.findAll('.conv-item')).toHaveLength(0)
    expect(wrapper.get('.conv-empty').text()).toContain('没有匹配的会话')

    await input.setValue('')
    expect(wrapper.findAll('.conv-item')).toHaveLength(2)
  })

  it('点击会话触发 select 并关闭移动端侧栏', async () => {
    const wrapper = mountList()
    await wrapper.findAll('.conv-item')[1].trigger('click')
    expect(wrapper.emitted('select')?.[0]).toEqual(['c2'])
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('新建会话触发 create 并关闭侧栏', async () => {
    const wrapper = mountList()
    await wrapper.get('.new-chat').trigger('click')
    expect(wrapper.emitted('create')).toHaveLength(1)
    expect(wrapper.emitted('close')).toHaveLength(1)
  })

  it('重命名读取 prompt 结果并提交', async () => {
    Object.defineProperty(window, 'prompt', {
      value: vi.fn().mockReturnValue('新的标题'),
      configurable: true,
    })
    const wrapper = mountList()
    await wrapper.findAll('.conv-actions .icon')[0].trigger('click')
    expect(wrapper.emitted('rename')?.[0]).toEqual(['c1', '新的标题'])
  })
})
