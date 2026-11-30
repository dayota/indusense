export async function modelManagementError(error: unknown): Promise<string> {
  const failure=error as {data?:unknown;message?:string}
  let data=failure?.data
  if(data instanceof Blob){try{data=JSON.parse(await data.text())}catch{data=undefined}}
  if(data && typeof data==='object' && 'detail' in data && typeof data.detail==='string')return data.detail
  return failure?.message ?? 'L’opération a échoué. Réessaie.'
}
