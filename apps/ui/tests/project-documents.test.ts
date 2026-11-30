import { mkdtemp, mkdir, writeFile, symlink, rm } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import { join } from 'node:path'
import assert from 'node:assert/strict'
import { test } from 'node:test'
import { DocumentAccessError, listDocuments, resolveDocument } from '../server/utils/project-documents.ts'

test('inventorie les Markdown et images récursivement et reflète les nouveaux fichiers', async () => {
  const root = await mkdtemp(join(tmpdir(), 'indusense-docs-'))
  try {
    await mkdir(join(root, 'guides'))
    await writeFile(join(root, 'guides', 'début.md'), '# Mon **guide**\n\nContenu')
    await writeFile(join(root, 'illustration.PNG'), 'image')
    await writeFile(join(root, 'private.yml'), 'secret')
    await writeFile(join(root, '.hidden.md'), '# Invisible')
    const files = await listDocuments(root)
    assert.equal(files.length, 2)
    assert.equal(files.find(file => file.kind === 'markdown')?.title, 'Mon guide')
    assert.equal(files.find(file => file.kind === 'markdown')?.folder, 'guides')
    assert.equal((await resolveDocument(root, 'illustration.PNG')).contentType, 'image/png')
    await writeFile(join(root, 'nouveau.markdown'), '# Nouveau')
    assert.equal((await listDocuments(root)).length, 3)
  } finally { await rm(root, { recursive: true, force: true }) }
})

test('refuse traversées, fichiers cachés, extensions non publiées et liens symboliques', async () => {
  const root = await mkdtemp(join(tmpdir(), 'indusense-docs-'))
  try {
    const docs = join(root, 'docs')
    await mkdir(docs)
    await writeFile(join(root, 'outside.md'), '# Privé')
    await writeFile(join(docs, 'safe.md'), '# Public')
    await writeFile(join(docs, 'private.yml'), 'secret')
    await symlink(join(root, 'outside.md'), join(docs, 'outside.md'))
    await symlink(root, join(docs, 'linked-folder'))
    for (const path of ['../outside.md', '/etc/passwd', '.hidden.md', 'private.yml', 'outside.md', 'linked-folder/outside.md', 'a\\..\\outside.md', 'missing.md', 'safe.md\0', '']) {
      await assert.rejects(resolveDocument(docs, path), error => error instanceof DocumentAccessError && error.statusCode === 404, path)
    }
    assert.deepEqual((await listDocuments(docs)).map(file => file.path), ['safe.md'])
    await assert.rejects(listDocuments(join(root, 'missing')), error => error instanceof DocumentAccessError && error.statusCode === 503)
  } finally { await rm(root, { recursive: true, force: true }) }
})
