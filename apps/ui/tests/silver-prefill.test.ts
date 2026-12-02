import assert from 'node:assert/strict'
import {test} from 'node:test'
import {prefillSilverTable} from '../app/utils/silver-prefill.ts'
import type {SilverTable} from '../app/types/silver.ts'

function table():SilverTable{return {name:'measures',source_table:'raw',justification:'',primary_key:[],joins:[],foreign_keys:[],derived_columns:[],rules:[],deduplication:{method:'',compare_columns:[],justification:''},columns:[{source_name:'value',target_name:'value',type:'',silver_type:'',nullable:null,null_values:[],unit:'',description:'',justification:'',conversion:{method:'',parameters:{},justification:''},privacy:{action:'',justification:''}}]}}
function proposal(){const value=table();value.justification='Description Bronze';Object.assign(value.columns[0]!,{type:'NUMBER',silver_type:'DOUBLE PRECISION',unit:'°C',description:'Température',nullable:true,conversion:{method:'identity',parameters:{},justification:'Aucune incompatibilité observée'}});value.deduplication.compare_columns=['value'];return value}

test('préremplissage technique sans déduire de politique et application idempotente',()=>{
  const value=table();assert.ok(prefillSilverTable(value,[proposal()],true)>0)
  assert.equal(value.columns[0]!.conversion.method,'identity');assert.equal(value.columns[0]!.unit,'°C')
  assert.deepEqual(value.deduplication.compare_columns,['value'])
  assert.equal(value.columns[0]!.privacy.action,'');assert.deepEqual(value.primary_key,[]);assert.equal(value.deduplication.method,'')
  assert.equal(value.columns[0]!.justification,'');assert.equal(prefillSilverTable(value,[proposal()],true),0)
})
test('conserver les saisies, conversions, unités et politiques existantes',()=>{
  const value=proposal();value.justification='Mon grain Silver';value.primary_key=['value'];value.columns[0]!.description='Ma description';value.columns[0]!.privacy={action:'redact',justification:'Décision explicite'}
  value.columns[0]!.conversion={method:'linear',parameters:{factor:1.8,offset:32},justification:'Conversion validée'}
  const before=structuredClone(value);assert.equal(prefillSilverTable(value,[proposal()],true),0);assert.deepEqual(value,before)
  value.columns[0]!.conversion={method:'',parameters:{},justification:''};value.columns[0]!.unit='°F'
  prefillSilverTable(value,[proposal()],true);assert.equal(value.columns[0]!.conversion.method,'')
})
test('ne pas convertir une colonne retirée ni utiliser un diagnostic périmé',()=>{
  const value=table();value.columns[0]!.privacy={action:'drop',justification:'Retrait explicite'}
  prefillSilverTable(value,[proposal()],true);assert.equal(value.columns[0]!.conversion.method,'');assert.deepEqual(value.deduplication.compare_columns,[])
  const stale=table();prefillSilverTable(stale,[proposal()],false);assert.equal(stale.columns[0]!.conversion.method,'');assert.deepEqual(stale.deduplication.compare_columns,[])
  const incomplete=table();incomplete.columns[0]!.source_name='';prefillSilverTable(incomplete,[proposal()],true);assert.deepEqual(incomplete.deduplication.compare_columns,[])
})
