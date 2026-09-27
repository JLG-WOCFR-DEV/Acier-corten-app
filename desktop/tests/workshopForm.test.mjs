import {test} from 'node:test';
import assert from 'node:assert/strict';
import {changeWorkshopRule,readWorkshopDraft,workshopDraftKey} from '../src/workshopForm.ts';
const profile={schema_version:2,kind:'WorkshopProfile',revision:1,name:'Fixture',rules:{holes:{value:'8 mm',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed'}}};
test('editing a rule revokes its confirmation without changing the stored profile',()=>{
 for(const [field,value] of [['value','9 mm'],['source','Other'],['date','2026-09-26'],['confirmed_by','Other']]){
  const next=changeWorkshopRule(profile,'holes',field,value);
  assert.equal(next.rules.holes.status,'provisional');assert.equal(profile.rules.holes.status,'confirmed');
 }
 assert.equal(changeWorkshopRule(profile,'holes','status','confirmed').rules.holes.status,'confirmed');
});
test('draft keeps its exact base and rejects incompatible fields before restoration',()=>{
 const draft={base:'a'.repeat(64),profile},raw=JSON.stringify(draft);
 assert.deepEqual(readWorkshopDraft(raw,{holes:'Trous'}),draft);
 assert.throws(()=>readWorkshopDraft(raw,{bridges:'Ponts'}));
 assert.throws(()=>readWorkshopDraft('{',{holes:'Trous'}));
 assert.equal(readWorkshopDraft(null,{holes:'Trous'}),null);
 assert.notEqual(workshopDraftKey('/a'),workshopDraftKey('/b'));
});
