// 片段在原文中的位置，由入库时写入
export interface RefMeta {
  filename?: string
  chunk?: number      // 第几段，从 0 开始
  start?: number      // 在原文中的起始字符位置
  end?: number
  total?: number      // 该文档一共几段
}

//引用来源片段
export interface RefItem {
  text: string;
  score: number;
  meta?: RefMeta
}

// 一次工具调用的执行步骤（执行过程里的每一行）
export interface ToolStep {
  id: string
  name: string
  args: Record<string, unknown>
  status: 'running' | 'done' | 'failed'
  ms?: number
}

//一条消息
export interface ChatMessage {
  role: 'user' | 'assistant',
  content: string,
  thinking?: string,
  steps?: ToolStep[],
  references?: RefItem[],
  isError?: boolean,
}

// SSE 流里每一帧的 JSON 结构
export interface SseChunk {
  error?: string
  type?: 'references' | 'tool_call' | 'tool_result'
  items?: RefItem[]
  id?: string         // tool_call / tool_result 帧：一次工具调用的唯一 id
  name?: string       // tool_call / tool_result 帧：工具名
  args?: Record<string, unknown>   // tool_call 帧：工具参数
  query?: string      // 旧版 tool_call 帧：检索词
  ok?: boolean        // tool_result 帧：工具是否成功
  ms?: number         // tool_result 帧：耗时（毫秒）
  choices?: Array<{
    delta?: {
      content?: string
      reasoning_content?: string
    }
  }>
}