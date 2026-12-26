// 片段在原文中的位置，由入库时写入
export interface RefMeta {
  filename?: string
  chunk?: number      // 第几段，从 0 开始
  start?: number      // 在原文中的起始字符位置
  end?: number
  total?: number      // 该文档一共几段
}

// 引用来源片段
export interface RefItem {
  text: string
  score: number
  meta?: RefMeta
}

// 一次工具调用的执行步骤（执行过程里的每一行）
export interface ToolStep {
  id: string
  name: string
  args: Record<string, unknown>
  status: 'running' | 'waiting' | 'done' | 'failed' | 'cancelled'
  ms?: number
  confirmId?: string
}

// 一条消息
export interface ChatMessage {
  id?: string
  role: 'user' | 'assistant'
  content: string
  thinking?: string
  steps?: ToolStep[]
  references?: RefItem[]
  isError?: boolean
  stopped?: boolean
}

// SSE 流里每一帧的 JSON 结构
export interface SseChunk {
  error?: string
  type?: 'references' | 'tool_call' | 'tool_result' | 'tool_confirm' | 'summary'
  items?: RefItem[]
  id?: string
  tool_call_id?: string
  name?: string
  args?: Record<string, unknown>
  query?: string
  ok?: boolean
  cancelled?: boolean
  ms?: number
  text?: string        // summary 帧：摘要正文
  count?: number       // summary 帧：已摘要的前缀条数
  choices?: Array<{
    delta?: {
      content?: string
      reasoning_content?: string
    }
  }>
}
