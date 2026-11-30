import { DocumentAccessError, listDocuments } from '../../utils/project-documents'

export default defineEventHandler(async (event) => {
  setHeader(event, 'Cache-Control', 'no-store')
  try { return await listDocuments(useRuntimeConfig(event).documentationRoot) }
  catch (error) {
    if (error instanceof DocumentAccessError) throw createError({ statusCode: error.statusCode, message: error.message })
    throw createError({ statusCode: 503, message: 'Impossible de lire la bibliothèque de documentation.' })
  }
})
