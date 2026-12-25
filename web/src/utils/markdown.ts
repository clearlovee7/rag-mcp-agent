import { Marked, type RendererObject, type Tokens } from 'marked'
import DOMPurify from 'dompurify'
import hljs from 'highlight.js/lib/core'
import bash from 'highlight.js/lib/languages/bash'
import css from 'highlight.js/lib/languages/css'
import diff from 'highlight.js/lib/languages/diff'
import go from 'highlight.js/lib/languages/go'
import java from 'highlight.js/lib/languages/java'
import javascript from 'highlight.js/lib/languages/javascript'
import json from 'highlight.js/lib/languages/json'
import markdown from 'highlight.js/lib/languages/markdown'
import python from 'highlight.js/lib/languages/python'
import scss from 'highlight.js/lib/languages/scss'
import sql from 'highlight.js/lib/languages/sql'
import typescript from 'highlight.js/lib/languages/typescript'
import xml from 'highlight.js/lib/languages/xml'
import yaml from 'highlight.js/lib/languages/yaml'
import 'highlight.js/styles/github-dark.min.css'

hljs.registerLanguage('bash', bash)
hljs.registerLanguage('sh', bash)
hljs.registerLanguage('shell', bash)
hljs.registerLanguage('css', css)
hljs.registerLanguage('diff', diff)
hljs.registerLanguage('go', go)
hljs.registerLanguage('java', java)
hljs.registerLanguage('javascript', javascript)
hljs.registerLanguage('js', javascript)
hljs.registerLanguage('json', json)
hljs.registerLanguage('markdown', markdown)
hljs.registerLanguage('md', markdown)
hljs.registerLanguage('python', python)
hljs.registerLanguage('py', python)
hljs.registerLanguage('scss', scss)
hljs.registerLanguage('sql', sql)
hljs.registerLanguage('typescript', typescript)
hljs.registerLanguage('ts', typescript)
hljs.registerLanguage('html', xml)
hljs.registerLanguage('xml', xml)
hljs.registerLanguage('vue', xml)
hljs.registerLanguage('yaml', yaml)
hljs.registerLanguage('yml', yaml)

function escapeHtml(raw: string): string {
  return raw
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

const renderer: RendererObject = {
  code({ text, lang }: Tokens.Code) {
    const cleanLang = (lang || '').trim().split(/\s+/)[0] || ''
    let highlighted: string
    let displayLang = cleanLang || 'text'

    if (cleanLang && hljs.getLanguage(cleanLang)) {
      highlighted = hljs.highlight(text, { language: cleanLang }).value
    } else if (!cleanLang && text.length < 4000) {
      const auto = hljs.highlightAuto(text)
      highlighted = auto.value
      displayLang = auto.language || 'text'
    } else {
      highlighted = escapeHtml(text)
    }

    const langClass = cleanLang ? ` language-${escapeHtml(cleanLang)}` : ''
    return (
      `<div class="code-block">` +
      `<div class="code-head">` +
      `<span class="code-lang">${escapeHtml(displayLang)}</span>` +
      `<button type="button" class="code-copy" data-copy-code="1">复制代码</button>` +
      `</div>` +
      `<pre><code class="hljs${langClass}">${highlighted}</code></pre>` +
      `</div>`
    )
  },

  link(this, token: Tokens.Link) {
    const href = escapeHtml(token.href || '')
    const titleAttr = token.title ? ` title="${escapeHtml(token.title)}"` : ''
    const inner = this.parser.parseInline(token.tokens)
    return `<a href="${href}"${titleAttr} target="_blank" rel="noopener noreferrer">${inner}</a>`
  },

  table(this, token: Tokens.Table) {
    let headerCells = ''
    for (let i = 0; i < token.header.length; i++) {
      const cell = token.header[i]!
      const align = token.align[i] ? ` style="text-align:${token.align[i]}"` : ''
      headerCells += `<th${align}>${this.parser.parseInline(cell.tokens)}</th>`
    }

    let bodyRows = ''
    for (const row of token.rows) {
      let rowCells = ''
      for (let i = 0; i < row.length; i++) {
        const cell = row[i]!
        const align = token.align[i] ? ` style="text-align:${token.align[i]}"` : ''
        rowCells += `<td${align}>${this.parser.parseInline(cell.tokens)}</td>`
      }
      bodyRows += `<tr>${rowCells}</tr>`
    }

    return (
      `<div class="table-wrap">` +
      `<table><thead><tr>${headerCells}</tr></thead><tbody>${bodyRows}</tbody></table>` +
      `</div>`
    )
  },
}

const markedInstance = new Marked({
  gfm: true,
  breaks: true,
  renderer,
})

export function renderMarkdown(text: string): string {
  if (!text) return ''
  const rawHtml = markedInstance.parse(text) as string
  return DOMPurify.sanitize(rawHtml, {
    ADD_TAGS: ['button'],
    ADD_ATTR: ['target', 'rel', 'data-copy-code', 'type'],
  })
}

export async function copyToClipboard(text: string): Promise<boolean> {
  try {
    if (navigator.clipboard && window.isSecureContext) {
      await navigator.clipboard.writeText(text)
      return true
    }
  } catch {
    // Fallback below
  }

  try {
    const ta = document.createElement('textarea')
    ta.value = text
    ta.style.position = 'fixed'
    ta.style.opacity = '0'
    document.body.appendChild(ta)
    ta.select()
    const ok = document.execCommand('copy')
    document.body.removeChild(ta)
    return ok
  } catch {
    return false
  }
}
