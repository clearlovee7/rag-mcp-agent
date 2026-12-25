const TOOL_LABELS: Record<string, string> = {
  search_knowledge_base: '检索知识库',
  list_documents: '查询文档列表',
  calculate: '算术计算',
  delete_document: '删除文档',
  count_text: '文本统计',
  current_time: '获取时间',
  divide: '精确除法',
}

export function getToolLabel(name: string): string {
  return TOOL_LABELS[name] ?? name
}

export function isDangerousTool(name: string): boolean {
  return name === 'delete_document'
}

export function formatToolArgs(args?: Record<string, unknown>): string {
  if (!args || Object.keys(args).length === 0) return ''
  if (typeof args.query === 'string') return args.query
  if (typeof args.expression === 'string') return args.expression
  if (typeof args.filename === 'string') return args.filename
  if (typeof args.text === 'string') {
    return args.text.length > 48 ? `${args.text.slice(0, 48)}…` : args.text
  }
  return Object.entries(args)
    .map(([k, v]) => `${k}=${typeof v === 'string' ? v : JSON.stringify(v)}`)
    .join(', ')
}

export function formatMs(ms?: number): string {
  if (ms === undefined || ms === null) return ''
  if (ms < 1000) return `${ms}ms`
  return `${(ms / 1000).toFixed(1)}s`
}

export function getFileExt(filename: string): string {
  const dot = filename.lastIndexOf('.')
  if (dot < 0 || dot === filename.length - 1) return 'FILE'
  return filename.slice(dot + 1).toUpperCase().slice(0, 5)
}
