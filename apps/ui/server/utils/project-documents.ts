import { readdir, readFile, realpath, stat } from 'node:fs/promises'
import { extname, isAbsolute, relative, resolve, sep } from 'node:path'
import type { ProjectDocument } from '../../shared/types/documentation.ts'

const imageTypes: Record<string, string> = {
  '.png': 'image/png', '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
  '.gif': 'image/gif', '.webp': 'image/webp', '.avif': 'image/avif', '.svg': 'image/svg+xml',
}
export class DocumentAccessError extends Error {
  statusCode: number
  constructor(statusCode: number, message: string) { super(message); this.statusCode = statusCode }
}
const kindFor = (path: string) => ['.md', '.markdown'].includes(extname(path).toLowerCase())
  ? 'markdown' : imageTypes[extname(path).toLowerCase()] ? 'image' : null

function inside(root: string, path: string) {
  const remainder = relative(root, path)
  return remainder !== '' && remainder !== '..' && !remainder.startsWith(`..${sep}`) && !isAbsolute(remainder)
}

async function docsRoot(directory: string) {
  try { return await realpath(directory) }
  catch { throw new DocumentAccessError(503, 'Le dossier de documentation est indisponible. Vérifiez son montage dans le service UI.') }
}

export async function resolveDocument(directory: string, path: string) {
  if (!path || isAbsolute(path) || path.includes('\\') || path.includes('\0')
    || path.split('/').some(part => !part || part.startsWith('.')) || !kindFor(path)) {
    throw new DocumentAccessError(404, 'Document introuvable')
  }
  const root = await docsRoot(directory)
  try {
    const candidate = resolve(root, path)
    if (!inside(root, candidate)) throw new Error('outside')
    const actual = await realpath(candidate)
    if (!inside(root, actual) || actual !== candidate) throw new Error('symlink')
    const info = await stat(actual)
    if (!info.isFile()) throw new Error('not a file')
    return { absolutePath: actual, info, contentType: kindFor(path) === 'markdown' ? 'text/plain; charset=utf-8' : imageTypes[extname(path).toLowerCase()]! }
  } catch { throw new DocumentAccessError(404, 'Document introuvable') }
}

export async function listDocuments(directory: string): Promise<ProjectDocument[]> {
  const root = await docsRoot(directory)
  const documents: ProjectDocument[] = []
  async function visit(folder: string) {
    const entries = await readdir(resolve(root, folder), { withFileTypes: true })
    for (const entry of entries) {
      if (entry.name.startsWith('.') || entry.isSymbolicLink()) continue
      const path = folder ? `${folder}/${entry.name}` : entry.name
      if (entry.isDirectory()) { await visit(path); continue }
      const kind = kindFor(path)
      if (!entry.isFile() || !kind) continue
      try {
        const { absolutePath, info } = await resolveDocument(root, path)
        const heading = kind === 'markdown' ? (await readFile(absolutePath, 'utf8')).match(/^#\s+(.+)\r?$/m)?.[1] : null
        documents.push({ path, folder, kind, size: info.size, modifiedAt: info.mtime.toISOString(), title: heading?.replace(/[*`]/g, '').trim() || entry.name })
      } catch (error) {
        // Un fichier supprimé pendant l'inventaire sera absent jusqu'à l'actualisation.
        if (!(error instanceof DocumentAccessError) || error.statusCode !== 404) throw error
      }
    }
  }
  await visit('')
  return documents.sort((left, right) => left.path.localeCompare(right.path, 'fr', { numeric: true }))
}
