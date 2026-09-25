import {test} from 'node:test';
import assert from 'node:assert/strict';
import {nameDraftKey,readNameDraft,nameDraftStatus,writeNameDraft,clearNameDraft,storedNames,validNames} from '../src/variantNameDraft.ts';
const study={id:'lot-a',panel:1,name:'Lot enregistré',identity:{version:2},variants:[{index:1,thickness_mm:1,name:'Fine'},{index:2,thickness_mm:3,name:'Épaisse'}]};
const key=nameDraftKey('/project',study.id);
function storage(){const values=new Map();return {getItem:k=>values.get(k)??null,setItem:(k,v)=>values.set(k,v),removeItem:k=>values.delete(k)};}
test('typing survives remount/reload without applying names or changing the saved batch',()=>{
 const s=storage(),before=JSON.stringify(study),values={name:'Essai jardin',variants:{1:'',2:'Trois millimètres'}};
 const raw=writeNameDraft(s,key,null,study,values),copy=readNameDraft(s.getItem(key),study.id);
 assert.deepEqual(copy.values,values);assert.equal(nameDraftStatus(copy,study),'recoverable');
 assert.equal(validNames(copy.values),false);assert.equal(JSON.stringify(study),before);
 assert.notEqual(key,nameDraftKey('/other',study.id));assert.notEqual(key,nameDraftKey('/project','lot-b'));
 assert.equal(clearNameDraft(s,key,raw),true);assert.equal(s.getItem(key),null);
});
test('a changed identity or variant set is a conflict; names actually saved resolve the copy',()=>{
 const s=storage(),values={...storedNames(study),name:'  Jardin  '};
 const copy=readNameDraft(writeNameDraft(s,key,null,study,values),study.id);
 assert.equal(nameDraftStatus(copy,{...study,identity:{version:3}}),'conflict');
 assert.equal(nameDraftStatus(copy,{...study,variants:[study.variants[0]]}),'conflict');
 assert.equal(nameDraftStatus(copy,{...study,name:'Jardin',identity:{version:3}}),'applied');
});
test('a late successful request cannot delete newer typing and stale writes are rejected',()=>{
 const s=storage(),raw=writeNameDraft(s,key,null,study,{...storedNames(study),name:'Premier'});
 const newer=writeNameDraft(s,key,raw,study,{...storedNames(study),name:'Deuxième'});
 assert.equal(clearNameDraft(s,key,raw),false);assert.equal(s.getItem(key),newer);
 assert.throws(()=>writeNameDraft(s,key,raw,study,storedNames(study)),/autre fenêtre/);
 assert.equal(s.getItem(key),newer);
});
test('failed storage writes leave the previous recoverable copy intact',()=>{
 const s=storage(),raw=writeNameDraft(s,key,null,study,{...storedNames(study),name:'Conservé'});
 const failing={...s,setItem:()=>{throw Error('quota');}};
 assert.throws(()=>writeNameDraft(failing,key,raw,study,{...storedNames(study),name:'Nouveau'}),/quota/);
 assert.equal(s.getItem(key),raw);
});
test('foreign, oversized and malformed copies are refused without deleting them',()=>{
 const s=storage(),raw=writeNameDraft(s,key,null,study,storedNames(study)),copy=JSON.parse(raw);
 for(const value of [{...copy,schema_version:99},{...copy,study_id:'other'},{...copy,base_version:-1},{...copy,saved_utc:'bad'},
  {...copy,values:{name:'a',variants:{1:0}}},{...copy,values:{name:'a',variants:{foreign:'b'}}},
  {...copy,values:{name:'x'.repeat(121),variants:{1:'b'}}}])assert.throws(()=>readNameDraft(JSON.stringify(value),study.id));
 assert.throws(()=>readNameDraft('{',study.id));assert.throws(()=>readNameDraft(' '.repeat(32769),study.id));
 assert.equal(readNameDraft(null,study.id),null);assert.equal(s.getItem(key),raw);
});
