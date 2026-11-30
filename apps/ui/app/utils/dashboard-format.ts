export function formatDashboardDate(value:string|null|undefined,dateOnly=false){
  if(!value)return '—'
  const date=new Date(value)
  return dateOnly ? date.toLocaleDateString('fr-FR',{timeZone:'Europe/Paris'}) : date.toLocaleString('fr-FR',{timeZone:'Europe/Paris'})
}
