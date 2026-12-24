import {test} from 'node:test';
import assert from 'node:assert/strict';
import {changeWorkshopRule,readWorkshopDraft,workshopConfirmationMissing,workshopDraftKey} from '../src/workshopForm.ts';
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
import {enableNumericWorkshop,enableReferenceWorkshop,workshopFields,workshopInputsValid,workshopMeasurementValid,measuredWorkshopKeys,changeWorkshopMeasurement} from '../src/workshopForm.ts';
import {designPressure,provisionalFields,SITE_DEFAULTS,siteIssue,siteOf} from '../src/siteForm.ts';
const v3={schema_version:3,kind:'WorkshopProfile',revision:2,name:'Fixture',rules:{
 holes:{value:'8 mm',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed',measurement:{unit:'mm',value:8}},
 material:{value:'S355J2W',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed',measurement:null}}};
test('schema 4 keeps every v3 rule and adds empty provisional rubrics',()=>{
 const v4=enableNumericWorkshop(v3);
 assert.equal(v4.schema_version,4);assert.equal(v4.revision,2);
 assert.deepEqual(v4.rules.holes,v3.rules.holes);assert.deepEqual(v4.rules.material,v3.rules.material);
 assert.deepEqual(Object.keys(v4.rules).filter(k=>!(k in v3.rules)),['process','sheet_formats','inner_radius','lead_in','thickness_factors','cut_density']);
 assert.ok(['process','sheet_formats'].every(k=>v4.rules[k].measurement===null&&v4.rules[k].status==='provisional'));
 assert.equal(enableNumericWorkshop(v4),v4);
 assert.deepEqual(Object.keys(workshopFields({holes:'Trous',material:'Matière'},4)).length,8);
 assert.deepEqual(Object.keys(workshopFields({holes:'Trous',process:'Procédé'},3)),['holes']);
 assert.ok(measuredWorkshopKeys(4).includes('sheet_formats')&&!measuredWorkshopKeys(3).includes('sheet_formats'));
});
test('schema 4 measurements are checked before saving and the draft keeps its version',()=>{
 assert.ok(workshopMeasurementValid({process:'jet_eau'},'process'));
 assert.ok(!workshopMeasurementValid({process:'laser'},'process'));
 assert.ok(workshopMeasurementValid({unit:'mm',formats:[{width_mm:1250,height_mm:2500}]},'sheet_formats'));
 assert.ok(!workshopMeasurementValid({unit:'mm',formats:[{width_mm:null,height_mm:2500}]},'sheet_formats'));
 assert.ok(!workshopMeasurementValid({bridges:1,holes:11,borders:1},'thickness_factors'));
 assert.ok(workshopMeasurementValid({unit:'m/m2',value:45},'cut_density'));
 assert.ok(!workshopMeasurementValid({outer_layer:'A',inner_layer:'A',direction:'any'},'dxf'));
 const v4=changeWorkshopMeasurement(v3,'process',{process:'plasma'});
 assert.equal(v4.rules.process.measurement.process,'plasma');assert.ok(workshopInputsValid(v4));
 const raw=JSON.stringify({base:'b'.repeat(64),profile:v4});
 assert.equal(readWorkshopDraft(raw,{holes:'Trous',material:'Matière'}).profile.schema_version,4);
});
test('site entry: provisional defaults, bounds and design pressure',()=>{
 assert.deepEqual(siteOf({}),SITE_DEFAULTS);
 assert.ok(Math.abs(designPressure(SITE_DEFAULTS)-1.17)<1e-9);
 assert.equal(provisionalFields(SITE_DEFAULTS).length,4);
 assert.deepEqual(provisionalFields({...SITE_DEFAULTS,source:'Étude fictive'}),[]);
 assert.equal(siteIssue(SITE_DEFAULTS),'');
 assert.match(siteIssue({...SITE_DEFAULTS,cp_net:0}),/cp_net/);
 assert.match(siteIssue({...SITE_DEFAULTS,supports:'posts_with_brackets',brackets_per_edge:null}),/Pattes/);
 assert.equal(siteIssue({...SITE_DEFAULTS,supports:'posts_with_brackets',brackets_per_edge:3}),'');
});
import {applyComfortPreset,comfortPresetSource} from '../src/workshopForm.ts';
test('the comfort preset fills provisional schema 4 rules and keeps confirmed ones',()=>{
 const empty={value:'',source:'',date:'',confirmed_by:'',status:'provisional',measurement:null};
 const keys=['material','thicknesses','dxf','bridges','holes','borders','tolerance','finish','handling','quantities'];
 const full={...v3,rules:{...Object.fromEntries(keys.map(k=>[k,empty])),...v3.rules}};
 const {profile:next,skipped}=applyComfortPreset(full);
 assert.equal(next.schema_version,4);assert.deepEqual(skipped,['holes']);
 assert.deepEqual(next.rules.holes,v3.rules.holes);
 assert.deepEqual(next.rules.bridges.measurement,{unit:'mm',value:4});
 assert.deepEqual(next.rules.borders.measurement,{unit:'mm',value:40});
 assert.deepEqual(next.rules.thickness_factors.measurement,{bridges:2,holes:1.5,borders:2});
 assert.deepEqual(next.rules.inner_radius.measurement,{unit:'mm',value:1});
 for(const key of ['bridges','borders','thickness_factors','inner_radius','thicknesses']){
  const row=next.rules[key];
  assert.equal(row.status,'provisional');assert.equal(row.source,comfortPresetSource);assert.equal(row.date,'2026-10-26');
 }
 // Thicknesses get guidance only: a 3 mm project stays inside the profile.
 assert.equal(next.rules.thicknesses.measurement,null);
 assert.deepEqual(next.rules.material,full.rules.material);
 assert.ok(workshopInputsValid(next));
});
test('a rule says what it still lacks before the workshop can confirm it',()=>{
 const empty={value:'',source:'',date:'',confirmed_by:'',status:'provisional',measurement:null};
 const v4={schema_version:4,kind:'WorkshopProfile',revision:0,name:'',rules:{bridges:empty}};
 assert.deepEqual(workshopConfirmationMissing(v4,'bridges'),['nom de l’atelier','valeur et domaine','source','date de la source','confirmée par','mesure']);
 // The date shown by an empty date field is not a date: only the stored value counts.
 const filled={...v4,name:'Atelier',rules:{bridges:{...empty,value:'10 mm',source:'Essai',confirmed_by:'Recette',measurement:{unit:'mm',value:10}}}};
 assert.deepEqual(workshopConfirmationMissing(filled,'bridges'),['date de la source']);
 assert.deepEqual(workshopConfirmationMissing(changeWorkshopRule(filled,'bridges','date','2026-10-31'),'bridges'),[]);
 assert.deepEqual(workshopConfirmationMissing(profile,'holes'),[]);
});

test('schema 6 adds the verdict references without touching schema 4 and 5 rules',()=>{
 const v4=enableNumericWorkshop({...v3,rules:{...v3.rules,handling:{value:'2 personnes',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed',measurement:null}}});
 const v6=enableReferenceWorkshop(v4);
 assert.equal(v6.schema_version,6);assert.deepEqual(v6.stock,[]);
 assert.deepEqual(v6.rules.holes,v4.rules.holes);
 assert.equal(v6.rules.handling.status,'provisional');assert.equal(v6.rules.handling.value,'2 personnes');
 assert.ok(['long_bridges','open_area'].every(k=>v6.rules[k].measurement===null&&v6.rules[k].status==='provisional'));
 assert.equal(enableReferenceWorkshop(v6),v6);
 assert.ok(['long_bridges','open_area','handling'].every(k=>measuredWorkshopKeys(6).includes(k)&&!measuredWorkshopKeys(5).includes(k)));
 assert.ok('open_area' in workshopFields({holes:'Trous'},6)&&!('open_area' in workshopFields({holes:'Trous'},5)));
 assert.ok(workshopMeasurementValid({unit:'mm',value:12,length_mm:100},'long_bridges'));
 assert.ok(!workshopMeasurementValid({unit:'mm',value:12,length_mm:null},'long_bridges'));
 assert.ok(workshopMeasurementValid({unit:'%',value:55},'open_area')&&!workshopMeasurementValid({unit:'%',value:100},'open_area'));
 assert.ok(workshopMeasurementValid({unit:'kg',value:30},'handling')&&!workshopMeasurementValid({unit:'kg',value:0},'handling'));
});
import {enableScopedWorkshop,confirmForScope,toReconfirm,scopeText} from '../src/workshopForm.ts';
test('schema 7 keeps earlier confirmations but no longer knows the sheet they were given for',()=>{
 const v7=enableScopedWorkshop(v3.rules.handling?v3:{...v3,rules:{...v3.rules,handling:{value:'',source:'',date:'',confirmed_by:'',status:'provisional',measurement:null}}});
 assert.equal(v7.schema_version,7);assert.equal(v7.rules.holes.status,'confirmed');assert.equal(v7.rules.holes.domain,null);
 assert.ok(['slots','kerf','warp','placement'].every(k=>v7.rules[k].measurement===null&&measuredWorkshopKeys(7).includes(k)&&!measuredWorkshopKeys(6).includes(k)));
 assert.equal(enableScopedWorkshop(v7),v7);
 const scope={grade:'S355J2WP',thickness_mm:2,process:'laser_fibre'},state={profile:v7,scope,outside_scope:['holes']};
 assert.ok(toReconfirm(state,v7,'holes'));assert.ok(!toReconfirm(state,v7,'material'));
 const again=confirmForScope(v7,'holes',scope);
 assert.deepEqual(again.rules.holes.domain,scope);assert.ok(!toReconfirm(state,again,'holes'));
 assert.equal(scopeText(scope),'S355J2WP, 2 mm, laser fibre');
 assert.equal(scopeText({grade:null,thickness_mm:2.5,process:'to_confirm'}),'nuance à préciser, 2,5 mm, procédé à confirmer');
});
test('a sheet placement asks for its six answers',()=>{
 const full={unit:'mm',edge_mm:0,spacing_mm:10,edges_deducted:false,spacing_covers_cut:true,rotations:'half_turn',face:'free'};
 assert.ok(workshopMeasurementValid(full,'placement'));
 for(const key of ['edge_mm','spacing_mm','edges_deducted','spacing_covers_cut','rotations','face'])
  assert.ok(!workshopMeasurementValid({...full,[key]:null},'placement'),key);
 assert.ok(!workshopMeasurementValid({...full,edge_mm:-1},'placement'));
 assert.ok(workshopMeasurementValid({unit:'mm/m',value:3},'warp')&&!workshopMeasurementValid({unit:'mm',value:3},'warp'));
 assert.ok(!workshopMeasurementValid({unit:'mm',value:30},'kerf')&&workshopMeasurementValid({unit:'mm',value:30},'slots'));
});

test('renaming the workshop counts the confirmations it has to give again', async () => {
  const { reopenedRules } = await import('../src/workshopForm.ts');
  const rules = (first, second) => ({ holes: { status: first }, bridges: { status: second } });
  const kept = { name: 'Atelier A', rules: rules('confirmed', 'provisional') };
  assert.equal(reopenedRules(kept, { name: 'Atelier B', rules: rules('provisional', 'provisional') }), 1);
  assert.equal(reopenedRules(kept, { name: 'Atelier B', rules: rules('confirmed', 'provisional') }), 0);
  assert.equal(reopenedRules(kept, { name: 'Atelier A', rules: rules('provisional', 'provisional') }), 0);
});
