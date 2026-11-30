import { createReadStream } from 'node:fs'
import { basename } from 'node:path'
import { DocumentAccessError, resolveDocument } from '../../utils/project-documents'

export default defineEventHandler(async event => {
  try {
    const path = getRouterParam(event, 'path', { decode: true }) || ''
    const { absolutePath, info, contentType } = await resolveDocument(useRuntimeConfig(event).documentationRoot, path)
    setHeaders(event, {
      'Content-Type': contentType,
      'Content-Length': info.size,
      'Cache-Control': 'no-cache',
      'X-Content-Type-Options': 'nosniff',
      'Content-Security-Policy': "default-src 'none'; sandbox",
    })
    if (getQuery(event).download === '1') {
      setHeader(event, 'Content-Disposition', `attachment; filename*=UTF-8''${encodeURIComponent(basename(path))}`)
    }
    return sendStream(event, createReadStream(absolutePath))
  } catch (error) {
    if (error instanceof DocumentAccessError) throw createError({ statusCode: error.statusCode, message: error.message })
    throw error
  }
})
