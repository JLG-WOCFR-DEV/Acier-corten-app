import test from 'node:test';
import assert from 'node:assert/strict';
import {imageMaskBrief,initialCuttingSpec,cuttingSpecIssue,buildCuttingPrompt,buildRepairPrompt,buildRefusalRepairPrompt,checkedInputKey,canRepairWithBridges,checkHeading} from '../src/cuttingPrompt.ts';
import {cuttingEvidence} from '../src/cuttingFindings.ts';
import {buildImageRepairPrompt,maskImageSize,repairAreas,templateMetal} from '../src/cutting/maskImages.ts';

test('the exported template uses the effective frame and top-left reserved rectangles',()=>{
  const spec={...initialCuttingSpec(),width_mm:300,height_mm:450,protected_zones:[[80,40,15,20]]};
  const profile={name:'Oxymax',rules:{borders:{measurement:{unit:'mm',value:24}}}};
  const {layout,prompt}=imageMaskBrief('Deux bambous',spec,40,5,profile);
  assert.deepEqual(layout,{border:24,minimum:3});
  assert.match(prompt,/400 × 600 pixels/);
  assert.deepEqual(templateMetal(spec,layout.border),[
    [0,0,300,24],[0,426,300,450],[0,24,24,426],[276,24,300,426],[80,40,95,60],
  ]);
  const dense=maskImageSize(spec,0.01);
  assert.ok(dense.width*dense.height<=16_777_216 && Math.max(dense.width,dense.height)<=8192);
  assert.ok(dense.pixelsPerMinimum<4);
});

test('retouch areas keep finding numbers, clip to the panel and include actual defect extents',()=>{
  const at=(code,position_mm,evidence={})=>({code,position_mm,evidence,message:'Défaut',severity:'warning'});
  const entries=[
    at('OPEN_AREA',[10,10]),
    at('THIN_METAL',[-1,20]),
    at('CUT_DENSITY',[290,20],{window_width_mm:60,window_height_mm:80}),
    {...at('CLOSE_CUTS',null),cluster_bounds_mm:[22,42,37,49]},
    at('PROTECTED_ZONE_CUT',[100,100],{required_zone_mm:[80,70,50,45]}),
  ];
  const panel={width_mm:300,height_mm:450};
  const areas=repairAreas(entries,panel,5);
  assert.deepEqual(areas.map(({number,bounds})=>[number,bounds]),[
    [3,[255,0,300,65]],[4,[17,37,42,54]],[5,[80,70,130,115]],
  ]);
  assert.match(buildImageRepairPrompt(panel,areas[2]),/X de 80 à 130 mm et Y de 70 à 115 mm/);
  assert.match(buildImageRepairPrompt(panel,areas[2]),/Conserve tout le noir déjà présent/);
});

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
  assert.match(cuttingEvidence({measured_gap_mm:2,threshold_mm:8,rule_source:'cutting_brief'}),/Distance mesurée : 2 mm · Seuil appliqué : 8 mm · Source de la règle : brief de découpe/);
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

test('PNG mask uses the actual panel, material polarity, design minima and reserved areas',()=>{
  const spec={...initialCuttingSpec(),width_mm:320,height_mm:500,protected_zones:[[12,80,18,22]]};
  const profile={name:'Oxymax',rules:{bridges:{measurement:{unit:'mm',value:14}}}};
  const {prompt,issue}=imageMaskBrief('Deux tiges de bambou',spec,42,4,profile);
  assert.equal(issue,'');
  for(const part of ['Deux tiges de bambou','320 × 500 mm','Noir pur = métal','42 % de noir','±4 points','ponts noirs de 14 mm','x 12, y 80, largeur 18, hauteur 22 mm']) assert.ok(prompt.includes(part), part);
  assert.doesNotMatch(prompt,/<svg|viewBox/);
  assert.equal(imageMaskBrief('Arbre',spec,42,NaN).prompt,'');
  assert.equal(imageMaskBrief('Arbre',spec,42,4,{...profile,name:'Autre'}).prompt,'');
  assert.match(imageMaskBrief('Arbre',spec,5,1).issue,/métal imposé/);
  const overlap = {...spec, width_mm:100,height_mm:100,border_mm:10,protected_zones:[[0,0,50,50],[20,20,30,30]]};
  assert.match(imageMaskBrief('Arbre',overlap,48,1).issue,/52.0 %/);
  assert.equal(imageMaskBrief('Arbre',overlap,53,1).issue,'');
  assert.match(imageMaskBrief('Vagues',{...spec,thickness_mm:8,process:'plasma'},42,4).prompt,/ponts noirs de 16 mm, passages blancs de 12 mm/);
});

test('applyWorkshopProfileToSpec populates numeric thresholds, process, supplier and clears incompatible stock', async () => {
  const { applyWorkshopProfileToSpec } = await import('../src/cuttingPrompt.ts');
  const base = { ...initialCuttingSpec(), stock_reference: 'OLD-STOCK' };
  const profile = {
    name: 'Atelier Bretagne',
    rules: {
      material: { value: 'S355J2W Corten A' },
      bridges: { measurement: { unit: 'mm', value: 5 } },
      holes: { measurement: { unit: 'mm', value: 4 } },
      borders: { measurement: { unit: 'mm', value: 25 } },
      tolerance: { measurement: { unit: 'mm', value: 0.1 } },
      process: { measurement: { process: 'plasma' } },
    },
  };
  const { spec, applied } = applyWorkshopProfileToSpec(base, profile);
  assert.equal(spec.supplier, 'Atelier Bretagne');
  assert.equal(spec.material, 'S355J2W Corten A');
  assert.equal(spec.bridge_mm, 5);
  assert.equal(spec.hole_mm, 4);
  assert.equal(spec.border_mm, 25);
  assert.equal(spec.tolerance_mm, 0.1);
  assert.equal(spec.process, 'plasma');
  assert.equal(Object.hasOwn(spec, "stock_reference"), false);
  assert.deepEqual(applied, ['atelier', 'ponts', 'ouvertures', 'bordures', 'tolérance', 'procédé', 'matière']);
});

test('a resized mask brief clears stock and remains valid on the worker wire', async () => {
  const { withoutStockReference } = await import('../src/cuttingPrompt.ts');
  const { decodeWorkerPayload } = await import('../src/services/workerContracts.ts');
  const { Effect } = await import('effect');
  const selected = { ...initialCuttingSpec(), stock_reference: 'C3' };
  const spec = { ...withoutStockReference(selected), width_mm: 400, height_mm: 400 };
  const request = { operation: 'new_project', path: '/test/project', source: '/test/mask.png',
    image_brief: { spec, description: 'Motif', prompt: 'Masque', target: 40, tolerance: 5, local_attachments: true } };
  await Effect.runPromise(decodeWorkerPayload(request));
  assert.equal(Object.hasOwn(spec, 'stock_reference'), false);
  assert.equal(selected.stock_reference, 'C3');
});

test('briefContradictions flags a 30 % ± 5 pts metal target against the 50 % provisional open-area limit', async () => {
  const { briefContradictions } = await import('../src/cuttingPrompt.ts');
  const spec = initialCuttingSpec();
  const issues = briefContradictions(spec, 30, 5);
  assert.equal(issues.length, 1);
  assert.equal(issues[0].code, 'open_area_conflict');
  assert.equal(issues[0].ruleStatus, 'provisional');
  assert.equal(issues[0].minPanelOpenPercent, 65);
  assert.match(issues[0].detail, /65,0 %/);
  assert.match(issues[0].detail, /provisoire/);

  assert.deepEqual(briefContradictions(spec, 50, 5), []);

  const confirmedHigher = {
    name: 'Oxymax',
    rules: { open_area: { status: 'confirmed', measurement: { unit: '%', value: 70 } } },
  };
  assert.deepEqual(briefContradictions(spec, 30, 5, confirmedHigher), []);
  const confirmedStrict = {
    name: 'Oxymax',
    rules: { open_area: { status: 'confirmed', measurement: { unit: '%', value: 60 } } },
  };
  const strictIssues = briefContradictions(spec, 30, 5, confirmedStrict);
  assert.equal(strictIssues.length, 1);
  assert.equal(strictIssues[0].ruleStatus, 'confirmed');
});

test('A3 (D11): arbitration records author, reason, before/after, rule and reopens on scope change', async () => {
  const {
    arbitrationMatches,
    briefContradictions,
    buildArbitration,
    compatibleOpenAreaBand,
  } = await import('../src/cuttingPrompt.ts');
  const spec = initialCuttingSpec();
  const [conflict] = briefContradictions(spec, 30, 5);
  assert.equal(conflict.recommendedTargetPercent, 55);

  const adjusted = buildArbitration({
    choice: 'adjust_target',
    author: 'Jérôme',
    reason: 'Rester sous 50 % d’ajour.',
    contradiction: conflict,
    spec,
    target: 30,
    tolerance: 5,
    now: new Date('2026-12-21T12:00:00Z'),
  });
  assert.equal(adjusted.before.target_percent, 30);
  assert.equal(adjusted.after.target_percent, 55);
  assert.equal(adjusted.unit, '%');
  assert.equal(arbitrationMatches(adjusted, spec, 55, 5), true);
  // Changing target, tolerance, format or profile rule reopens arbitration.
  assert.equal(arbitrationMatches(adjusted, spec, 54, 5), false);
  assert.equal(arbitrationMatches(adjusted, spec, 55, 6), false);
  assert.equal(arbitrationMatches(adjusted, { ...spec, width_mm: spec.width_mm + 10 }, 55, 5), false);
  const confirmedProfile = {
    name: 'Oxymax',
    rules: { open_area: { status: 'confirmed', measurement: { unit: '%', value: 50 } } },
  };
  assert.equal(arbitrationMatches(adjusted, spec, 55, 5, confirmedProfile), false);

  const study = buildArbitration({
    choice: 'explore_study',
    author: 'Jérôme',
    reason: 'Étude lumineuse du bambou.',
    contradiction: conflict,
    spec,
    target: 30,
    tolerance: 5,
    now: new Date('2026-12-21T12:00:00Z'),
  });
  assert.equal(study.choice, 'explore_study');
  assert.equal(study.after.target_percent, 30);
  assert.equal(arbitrationMatches(study, spec, 30, 5), true);

  // Partial overlap (50 ± 5 -> metal 45..55, open 45..55 vs max 50 %): compatible metal band is 50..55 %.
  const band = compatibleOpenAreaBand(spec, 50, 5);
  assert.deepEqual(band, { minMetalPercent: 50, maxMetalPercent: 55, maxOpenPercent: 50, ruleStatus: 'provisional' });
  assert.equal(compatibleOpenAreaBand(spec, 60, 5), null);
});

test('B1: plain text brief stays valid and composition cues separate engine-driven rules from image guidance', async () => {
  const { buildCuttingPrompt, explainCompositionDrivers, imageMaskBrief } = await import('../src/cuttingPrompt.ts');
  const spec = initialCuttingSpec();
  // Text-only brief produces the exact same prompt with or without empty composition.
  assert.equal(buildCuttingPrompt('Bambous fins', spec), buildCuttingPrompt('Bambous fins', spec, null, {}));
  assert.equal(
    imageMaskBrief('Bambous fins', spec, 55, 5).prompt,
    imageMaskBrief('Bambous fins', spec, 55, 5, null, {}).prompt,
  );

  const intent = {
    rhythm: 'organic',
    dense_zones: 'bottom',
    dominant_direction: 'vertical',
    asymmetry: 'high',
    viewpoint: 'seated_terrace',
    preserve_detail: 'pointes libres des feuilles',
    forbidden_repetitions: 'pas de grille carrée',
  };
  const enriched = buildCuttingPrompt('Bambous fins', spec, null, intent);
  assert.match(enriched, /Rythme : organique/);
  assert.match(enriched, /Zones denses : bas du panneau plus dense/);
  assert.match(enriched, /Direction dominante : verticale/);
  assert.match(enriched, /Asymétrie : marquée/);
  assert.match(enriched, /terrasse assise/);
  assert.match(enriched, /pointes libres des feuilles/);
  assert.match(enriched, /pas de grille carrée/);

  const maskPrompt = imageMaskBrief('Bambous fins', spec, 55, 5, null, intent).prompt;
  assert.match(maskPrompt, /Composition souhaitée/);
  assert.match(maskPrompt, /pointes libres des feuilles/);

  const drivers = explainCompositionDrivers(spec, intent);
  assert.ok(drivers.driven_by_engine.some((line) => line.includes('Bordure continue')));
  assert.equal(drivers.prompt_and_image_guidance.length, 7);
  assert.equal(explainCompositionDrivers(spec, {}).prompt_and_image_guidance.length, 0);
});
