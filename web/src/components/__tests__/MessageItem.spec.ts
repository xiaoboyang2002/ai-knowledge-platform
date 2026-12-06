import { beforeEach, describe, expect, it, vi } from 'vitest'
import { flushPromises, mount } from '@vue/test-utils'
import { nextTick } from 'vue'
import MessageItem from '../MessageItem.vue'
import type { Message } from '../../types'

function msg(over: Partial<Message> = {}): Message {
  return {
    id: 'm1',
    role: 'assistant',
    content: '',
    created_at: '2026-01-01T00:00:00',
    ...over,
  }
}

const writeText = vi.fn().mockResolvedValue(undefined)

beforeEach(() => {
  Object.defineProperty(navigator, 'clipboard', {
    value: { writeText },
    configurable: true,
  })
  writeText.mockClear()
})

describe('MessageItem', () => {
  it('助手消息按 Markdown 渲染', () => {
    const wrapper = mount(MessageItem, {
      props: { message: msg({ content: '这是**重点**内容' }) },
    })
    expect(wrapper.get('.md strong').text()).toBe('重点')
    expect(wrapper.html()).not.toContain('**')
  })

  it('代码块注入语言标签和复制按钮，点击后复制并反馈', async () => {
    const wrapper = mount(MessageItem, {
      props: { message: msg({ content: '```python\nprint("hi")\n```' }) },
    })
    await nextTick()
    await nextTick()

    expect(wrapper.get('.code-lang').text()).toBe('python')
    const btn = wrapper.get('.code-copy')
    expect(btn.text()).toBe('复制')

    await btn.trigger('click')
    await flushPromises()
    expect(btn.text()).toBe('已复制')
    expect(writeText).toHaveBeenCalled()
    expect(String(writeText.mock.calls[0][0])).toContain('print')
  })

  it('复制整条回答', async () => {
    const wrapper = mount(MessageItem, {
      props: { message: msg({ content: '回答正文' }) },
    })
    await wrapper.get('.msg-meta .meta-btn').trigger('click')
    await flushPromises()
    expect(wrapper.get('.msg-meta .meta-btn').text()).toBe('已复制')
    expect(writeText).toHaveBeenCalledWith('回答正文')
  })

  it('用户消息可编辑并发出 edit 事件', async () => {
    const wrapper = mount(MessageItem, {
      props: { message: msg({ role: 'user', content: '旧问题' }) },
    })
    await wrapper.get('.msg-meta .meta-btn').trigger('click')

    const box = wrapper.get('.edit-area textarea')
    expect((box.element as HTMLTextAreaElement).value).toBe('旧问题')

    await box.setValue('修改后的问题')
    await wrapper.get('.edit-actions .mini.primary').trigger('click')

    expect(wrapper.emitted('edit')?.[0]).toEqual(['m1', '修改后的问题'])
    expect(wrapper.find('.edit-area').exists()).toBe(false)
  })

  it('streaming 时编辑按钮禁用', async () => {
    const wrapper = mount(MessageItem, {
      props: { message: msg({ role: 'user', content: '问题' }), disabled: true },
    })
    const btn = wrapper.get('.msg-meta .meta-btn')
    expect(btn.attributes('disabled')).toBeDefined()
    await btn.trigger('click')
    expect(wrapper.find('.edit-area').exists()).toBe(false)
  })

  it('渲染引用来源与停止标记', () => {
    const wrapper = mount(MessageItem, {
      props: {
        message: msg({
          content: '回答',
          stopped: true,
          sources: [{ idx: 1, source: 'tutorial/query.md' }],
        }),
      },
    })
    expect(wrapper.get('.badge').text()).toBe('已停止')
    expect(wrapper.get('.source-chip').text()).toContain('[1] tutorial/query.md')
  })

  it('有 document_id 的引用链接到文档详情页', () => {
    const wrapper = mount(MessageItem, {
      props: {
        message: msg({
          content: '回答',
          sources: [
            {
              idx: 1,
              source: 'doc-12',
              title: 'FastAPI 查询参数',
              document_id: 12,
              version: 2,
              category: 'guide',
            },
          ],
        }),
      },
    })
    const link = wrapper.get('a.source-link')
    expect(link.attributes('href')).toBe('/documents/12')
    expect(link.attributes('target')).toBe('_blank')
    expect(link.text()).toContain('FastAPI 查询参数')
    expect(link.text()).toContain('#12')
  })
})
