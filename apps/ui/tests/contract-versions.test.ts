import assert from 'node:assert/strict'
import {test} from 'node:test'
import {contractVersionChoices} from '../app/utils/contract-versions.ts'

test('mêmes choix correctif, mineur et majeur pour Bronze et Silver',()=>{
  assert.deepEqual(contractVersionChoices('1.2.3'),[{label:'Correctif',version:'1.2.4'},{label:'Mineur',version:'1.3.0'},{label:'Majeur',version:'2.0.0'}])
})
test('ne pas perdre de précision sur les versions et refuser un format invalide',()=>{
  assert.equal(contractVersionChoices('9007199254740993.0.0')[2]?.version,'9007199254740994.0.0')
  for(const version of ['', '1.0','invalid','1.2.3.4'])assert.deepEqual(contractVersionChoices(version),[])
})
