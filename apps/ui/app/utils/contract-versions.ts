export function contractVersionChoices(version:string){
  const match=version.match(/^([0-9]+)\.([0-9]+)\.([0-9]+)$/)
  if(!match)return []
  const major=BigInt(match[1]!),minor=BigInt(match[2]!),patch=BigInt(match[3]!)
  return [
    {label:'Correctif',version:`${major}.${minor}.${patch+1n}`},
    {label:'Mineur',version:`${major}.${minor+1n}.0`},
    {label:'Majeur',version:`${major+1n}.0.0`},
  ]
}
