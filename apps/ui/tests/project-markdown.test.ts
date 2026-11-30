import assert from 'node:assert/strict'
import { test } from 'node:test'
import { renderProjectMarkdown } from '../app/utils/project-markdown.ts'
import type { ProjectDocument } from '../shared/types/documentation.ts'

const documents: ProjectDocument[] = [
  { path: 'guides/page.md', title: 'Page', folder: 'guides', kind: 'markdown', size: 0, modifiedAt: '' },
  { path: 'guides/autre.md', title: 'Autre', folder: 'guides', kind: 'markdown', size: 0, modifiedAt: '' },
  { path: 'images/illustration.png', title: 'Image', folder: 'images', kind: 'image', size: 0, modifiedAt: '' },
]

test('résout les liens et images relatifs et produit des ancres uniques', () => {
  const output = renderProjectMarkdown('# Un titre\n\n## Un titre\n\n[Autre](autre.md#détail)\n\n![Illustration](../images/illustration.png)\n\n[Source](https://example.com)\n\n[Absent](../../README.md)', 'guides/page.md', documents)
  assert.deepEqual(output.headings.map(heading => heading.id), ['un-titre', 'un-titre-1'])
  assert.match(output.html, /href="\/documentation\/ressources\?fichier=guides%2Fautre.md#d%C3%A9tail"/)
  assert.match(output.html, /src="\/documentation-files\/images\/illustration.png"/)
  assert.match(output.html, /rel="noopener noreferrer"/)
  assert.doesNotMatch(output.html, /href="[^\"]*README/)
  assert.match(output.html, /<span[^>]+>Absent<\/span>/)
})

test('échappe le HTML et bloque les protocoles exécutables et les images hors bibliothèque', () => {
  const output = renderProjectMarkdown('<script>alert(1)</script>\n\n[Piège](javascript:alert(1))\n\n![Externe](https://example.com/tracker.png)\n\n| A | B |\n|---|---|\n| 1 | 2 |', 'guides/page.md', documents)
  assert.doesNotMatch(output.html, /<script|href="javascript:|<img/)
  assert.match(output.html, /&lt;script&gt;/)
  assert.match(output.html, /class="markdown-table"/)
})
