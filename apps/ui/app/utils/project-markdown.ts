import MarkdownIt from 'markdown-it'
import { documentFileUrl, documentPageUrl } from '../../shared/types/documentation.ts'
import type { ProjectDocument } from '../../shared/types/documentation.ts'

export function renderProjectMarkdown(source: string, path: string, documents: ProjectDocument[]) {
  const markdown = new MarkdownIt({ html: false, linkify: false, typographer: false })
  const known = new Map(documents.map(document => [document.path, document]))
  const headings: { id: string; title: string; level: number }[] = []
  const usedIds = new Map<string, number>()
  function localTarget(href: string) {
    try {
      const url = new URL(href, `https://docs.invalid/docs/${path.split('/').map(encodeURIComponent).join('/')}`)
      if (url.origin !== 'https://docs.invalid' || !url.pathname.startsWith('/docs/')) return null
      const target = known.get(decodeURIComponent(url.pathname.slice('/docs/'.length)))
      return target ? { document: target, hash: url.hash } : null
    } catch { return null }
  }
  markdown.core.ruler.push('project-documents', state => {
    for (let index = 0; index < state.tokens.length; index++) {
      const token = state.tokens[index]!
      if (token.type === 'heading_open') {
        const inline = state.tokens[index + 1]
        const title = inline?.children?.filter(child => ['text', 'code_inline'].includes(child.type)).map(child => child.content).join('') || inline?.content || ''
        const slug = title.toLocaleLowerCase('fr').replace(/[^\p{L}\p{N}\s-]/gu, '').trim().replace(/\s+/g, '-') || 'section'
        const count = usedIds.get(slug) || 0
        usedIds.set(slug, count + 1)
        const id = count ? `${slug}-${count}` : slug
        token.attrSet('id', id)
        headings.push({ id, title, level: Number(token.tag.slice(1)) })
      }
      let unavailableLink = false
      for (const child of token.children || []) {
        if (child.type === 'link_open') {
          const href = child.attrGet('href') || ''
          if (href.startsWith('#')) continue
          if (/^(https?:|mailto:)/i.test(href)) {
            child.attrSet('target', '_blank')
            child.attrSet('rel', 'noopener noreferrer')
            continue
          }
          const target = localTarget(href)
          if (target) child.attrSet('href', documentPageUrl(target.document.path) + target.hash)
          else {
            unavailableLink = true
            child.tag = 'span'
            child.attrs = [['title', 'Lien hors du dossier docs ou document absent de la bibliothèque.'], ['class', 'unavailable-document-link']]
          }
        } else if (child.type === 'link_close' && unavailableLink) {
          child.tag = 'span'
          unavailableLink = false
        } else if (child.type === 'image') {
          const target = localTarget(child.attrGet('src') || '')
          if (target?.document.kind === 'image') {
            child.attrSet('src', documentFileUrl(target.document.path))
            child.attrSet('loading', 'lazy')
          } else {
            child.type = 'text'; child.tag = ''; child.content = child.content || 'Image indisponible dans la bibliothèque'
          }
        }
      }
    }
  })
  markdown.renderer.rules.table_open = () => '<div class="markdown-table"><table>\n'
  markdown.renderer.rules.table_close = () => '</table></div>\n'
  return { html: markdown.render(source), headings }
}
