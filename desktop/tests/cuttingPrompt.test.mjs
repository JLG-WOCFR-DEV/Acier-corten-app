import test from 'node:test';
import assert from 'node:assert/strict';
import {initialCuttingSpec,cuttingSpecIssue,buildCuttingPrompt,buildRepairPrompt,buildRefusalRepairPrompt,checkedInputKey,cuttingEvidence,canRepairWithBridges,checkHeading} from '../src/cuttingPrompt.ts';

test('laser Oxymax brief uses the selected physical dimensions and actual check thresholds',()=>{
  const spec=initialCuttingSpec({panel_width_mm:200,panel_height_mm:300,thickness_mm:2,ligament_alert_mm:12,hole_alert_mm:5,tolerance_mm:.08});
  const prompt=buildCuttingPrompt('Un arbre',spec);
  assert.match(prompt,/Oxymax \(Bretagne\)/);
  assert.match(prompt,/au laser/);
  assert.match(prompt,/width="200mm" height="300mm" viewBox="0 0 200 300"/);
  assert.match(prompt,/ponts de métal : 12 mm/);
  assert.match(prompt,/ouvertures : 5 mm/);
  assert.match(prompt,/Épaisseur : 2 mm/);
  assert.match(prompt,/discrétisation.*0.08 mm/);
  assert.match(prompt,/aucun îlot flottant/);
  assert.match(prompt,/ne valide ni la fabrication/);
});

test('invalid and impossible briefs produce no usable prompt',()=>{
  const base=initialCuttingSpec();
  for(const spec of [{...base,width_mm:NaN},{...base,hole_mm:0},{...base,bridge_mm:500},{...base,tolerance_mm:10},{...base,material:''},{...base,supplier:''}]){
    assert.ok(cuttingSpecIssue(spec));
    assert.throws(()=>buildCuttingPrompt('Arbre',spec));
  }
  assert.throws(()=>buildCuttingPrompt('',base));
});

test('workshop declarations retain provenance and never invent a confirmation',()=>{
  const profile={name:'Oxymax',revision:2,rules:{bridges:{value:'Selon nuance',source:'Mail à obtenir',date:'',status:'provisional',confirmed_by:''}}};
  const prompt=buildCuttingPrompt('Arbre',initialCuttingSpec(),profile);
  assert.match(prompt,/Selon nuance \[provisoire ; source : Mail à obtenir/);
  assert.match(prompt,/signale le conflit/);
  assert.equal(profile.rules.bridges.status,'provisional');
});

test('a changed SVG or threshold invalidates its check; repair repeats real evidence',()=>{
  const spec=initialCuttingSpec(),key=checkedInputKey('<svg/>',spec);
  assert.notEqual(key,checkedInputKey('<svg>…</svg>',spec));
  assert.notEqual(key,checkedInputKey('<svg/>',{...spec,bridge_mm:10}));
  const prompt=buildRepairPrompt('Brief conservé',{findings:[{code:'CLOSE_CUTS',message:'Pont étroit',evidence:{measured_gap_mm:2,provisional_threshold_mm:8}}]});
  assert.match(prompt,/Brief conservé/);
  assert.match(prompt,/"measured_gap_mm":2/);
  assert.match(prompt,/SVG complet corrigé/);
});

test('a refused import gets a correction prompt without fabricated geometry measures',()=>{
  const prompt=buildRefusalRepairPrompt('Brief arbre','Chemin SVG ouvert');
  assert.match(prompt,/Chemin SVG ouvert/);
  assert.match(prompt,/Aucune mesure géométrique exploitable/);
  assert.match(cuttingEvidence({measured_gap_mm:2,threshold_mm:8,rule_source:'cutting_brief'}),/Distance mesurée : 2 mm · Seuil recommandé appliqué : 8 mm · Source de la règle : brief de découpe/);
});

test('only disconnected metal offers opening for bridge repair',()=>{
  const disconnected={code:'DISCONNECTED_METAL',severity:'error'};
  assert.equal(canRepairWithBridges({geometry_status:'rejected',findings:[disconnected,{code:'CLOSE_CUTS',severity:'warning'}]}),true);
  for(const findings of [[],[{code:'EMPTY',severity:'error'}],[disconnected,{code:'INVALID',severity:'error'}]])
    assert.equal(canRepairWithBridges({geometry_status:'rejected',findings}),false);
  assert.equal(canRepairWithBridges({geometry_status:'checked_in_supported_scope',findings:[]}),false);
});

test('a check heading shows the verdict label and never a bare « vérifié »',()=>{
  const verdict={schema_version:1,status:'ok',label:'Découpable selon les seuils provisoires',source:'default',criteria:[]};
  assert.equal(checkHeading({geometry_status:'checked_in_supported_scope',findings:[],verdict}),'Découpable selon les seuils provisoires');
  // Older checks without a verdict.
  assert.equal(checkHeading({geometry_status:'rejected',findings:[{code:'EMPTY',severity:'error',message:'',evidence:{}}]}),'Motif à corriger');
  assert.equal(checkHeading({geometry_status:'review_required',findings:[{code:'THIN_METAL',severity:'warning',message:'',evidence:{}}]}),'Observations à examiner');
  const quiet=checkHeading({geometry_status:'checked_in_supported_scope',findings:[]});
  assert.doesNotMatch(quiet,/vérifié/);
  assert.match(quiet,/provisoires/);
});

test('a finding cites both thresholds, each with its own confirmation',()=>{
  const text=cuttingEvidence({measured_gap_mm:2,threshold_mm:8,cuttable_mm:1.5,rule_source:'workshop_profile',rule_status:'confirmed',cuttable_source:'workshop_profile',cuttable_status:'provisional'});
  assert.equal(text,'Distance mesurée : 2 mm · Seuil recommandé appliqué : 8 mm · Seuil coupable : 1,5 mm · Source du seuil recommandé : profil atelier confirmé · Source du seuil coupable : profil atelier, non confirmé');
  assert.match(cuttingEvidence({threshold_mm:8,cuttable_mm:3,rule_source:'default',cuttable_source:'cuttable_factor'}),/Source du seuil recommandé : valeur provisoire par défaut · Source du seuil coupable : facteur coupable provisoire/);
});
