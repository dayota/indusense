export interface ProjectDocument {
  path: string
  title: string
  folder: string
  kind: 'markdown' | 'image'
  size: number
  modifiedAt: string
}

export const documentPageUrl = (path: string) => `/documentation/ressources?fichier=${encodeURIComponent(path)}`
export const documentFileUrl = (path: string) => `/documentation-files/${path.split('/').map(encodeURIComponent).join('/')}`
