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
import {enableNumericWorkshop,workshopFields,workshopInputsValid,workshopMeasurementValid,measuredWorkshopKeys,changeWorkshopMeasurement} from '../src/workshopForm.ts';
import {designPressure,provisionalFields,SITE_DEFAULTS,siteIssue,siteOf} from '../src/siteForm.ts';
const v3={schema_version:3,kind:'WorkshopProfile',revision:2,name:'Fixture',rules:{
 holes:{value:'8 mm',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed',measurement:{unit:'mm',value:8}},
 material:{value:'S355J2W',source:'Fixture',date:'2026-09-27',confirmed_by:'Test',status:'confirmed',measurement:null}}};
test('the latest schema keeps every v3 rule and adds empty provisional rubrics',()=>{
 const v4=enableNumericWorkshop(v3);
 assert.equal(v4.schema_version,5);assert.equal(v4.revision,2);
 assert.deepEqual(v4.rules.holes,v3.rules.holes);assert.deepEqual(v4.rules.material,v3.rules.material);
 assert.deepEqual(Object.keys(v4.rules).filter(k=>!(k in v3.rules)),['process','sheet_formats','inner_radius','lead_in','thickness_factors','cut_density','cuttable_bridges','cuttable_holes','cuttable_borders','cuttable_factors','long_bridges']);
 assert.ok(['process','sheet_formats'].every(k=>v4.rules[k].measurement===null&&v4.rules[k].status==='provisional'));
 assert.equal(enableNumericWorkshop(v4),v4);
 assert.deepEqual(Object.keys(workshopFields({holes:'Trous',material:'Matière'},4)).length,8);
 assert.deepEqual(Object.keys(workshopFields({holes:'Trous',process:'Procédé'},3)),['holes']);
 assert.ok(measuredWorkshopKeys(4).includes('sheet_formats')&&!measuredWorkshopKeys(3).includes('sheet_formats'));
 assert.deepEqual(Object.keys(workshopFields({holes:'Trous',material:'Matière'},5)).length,13);
 assert.ok(measuredWorkshopKeys(5).includes('cuttable_bridges')&&!measuredWorkshopKeys(4).includes('cuttable_bridges'));
});
test('a schema 4 profile reaches schema 5 with its rules and confirmations, cuttable rubrics empty',()=>{
 const v4={...enableNumericWorkshop(v3),schema_version:4};
 for(const k of ['cuttable_bridges','cuttable_holes','cuttable_borders','cuttable_factors','long_bridges'])delete v4.rules[k];
 v4.rules.process={...v4.rules.process,measurement:{process:'laser_fibre'},status:'provisional'};
 const v5=enableNumericWorkshop(v4);
 assert.equal(v5.schema_version,5);
 for(const k of Object.keys(v4.rules))assert.deepEqual(v5.rules[k],v4.rules[k]);
 assert.ok(['cuttable_bridges','long_bridges'].every(k=>v5.rules[k].measurement===null&&v5.rules[k].status==='provisional'));
});
test('schema 5 measurements: cuttable lengths, cuttable factors and the long-bridge rule',()=>{
 assert.ok(workshopMeasurementValid({unit:'mm',value:1.5},'cuttable_bridges'));
 assert.ok(!workshopMeasurementValid({unit:'mm',value:0},'cuttable_holes'));
 assert.ok(workshopMeasurementValid({bridges:0.5,holes:0.5,borders:0.5},'cuttable_factors'));
 assert.ok(!workshopMeasurementValid({bridges:0.5,holes:null,borders:0.5},'cuttable_factors'));
 assert.ok(workshopMeasurementValid({unit:'mm',length:100,factor:1.5},'long_bridges'));
 assert.ok(!workshopMeasurementValid({unit:'mm',length:100,factor:null},'long_bridges'));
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
 assert.equal(readWorkshopDraft(raw,{holes:'Trous',material:'Matière'}).profile.schema_version,5);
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
test('the comfort preset fills provisional rules, keeps confirmed ones and invents no cuttable threshold',()=>{
 const empty={value:'',source:'',date:'',confirmed_by:'',status:'provisional',measurement:null};
 const keys=['material','thicknesses','dxf','bridges','holes','borders','tolerance','finish','handling','quantities'];
 const full={...v3,rules:{...Object.fromEntries(keys.map(k=>[k,empty])),...v3.rules}};
 const {profile:next,skipped}=applyComfortPreset(full);
 assert.equal(next.schema_version,5);assert.deepEqual(skipped,['holes']);
 for(const k of ['cuttable_bridges','cuttable_holes','cuttable_borders','cuttable_factors','long_bridges'])assert.deepEqual(next.rules[k],empty);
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
import {pairedThreshold} from '../src/workshopForm.ts';
test('each recommended rubric shows its cuttable threshold and source, and the other way round',()=>{
 const v5=enableNumericWorkshop(v3);
 // Empty cuttable rubric: a provisional default, never presented as confirmed.
 assert.equal(pairedThreshold(v5,'holes'),'Seuil coupable (ce que la machine sait couper) : non renseigné, l’analyse applique une valeur provisoire par défaut (facteur coupable × épaisseur).');
 const declared=changeWorkshopMeasurement(v5,'cuttable_holes',{unit:'mm',value:1.5});
 assert.equal(pairedThreshold(declared,'holes'),'Seuil coupable (ce que la machine sait couper) : 1,5 mm (provisoire).');
 const confirmedPair={...declared,rules:{...declared.rules,cuttable_holes:{...declared.rules.cuttable_holes,status:'confirmed'}}};
 assert.equal(pairedThreshold(confirmedPair,'holes'),'Seuil coupable (ce que la machine sait couper) : 1,5 mm (confirmation déclarée).');
 // The confirmed 8 mm recommended hole of the v3 profile, seen from its cuttable rubric.
 assert.equal(pairedThreshold(v5,'cuttable_holes'),'Seuil recommandé (pour la tenue) : 8 mm (confirmation déclarée).');
 assert.equal(pairedThreshold(v5,'tolerance'),null);
 assert.equal(pairedThreshold({...v5,schema_version:4},'holes'),null);
});
