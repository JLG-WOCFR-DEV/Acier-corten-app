import test from 'node:test';
import assert from 'node:assert/strict';
import {assessMaterialCurve,curveFileLimit,materialCurveNote,parseMaterialCurve,readMaterialCurve,serializeMaterialCurve,stressAt,syntheticMaterialCurve} from '../src/materialCurve.ts';
import {assessBendingStudy,emptyBendingStudy,readStudyDraft,serializeStudyDraft} from '../src/bendingStudy.ts';
import {defaultBend} from '../src/workshopBendingModel.ts';
const external=()=>({...syntheticMaterialCurve(),grade:'Nuance de test',delivery_state:'État de test',source:'Essai déclaré (recette)',provenance:'declared_external',test_orientation:'longitudinal',temperature_C:20});
const context=(c=external())=>({grade:c.grade,deliveryState:c.delivery_state,thicknessMm:3});
const data=()=>({kind:'geometry',schema_version:1,panel:1,current:true,revision_id:'rev-curve',width_mm:200,height_mm:300,thickness_mm:3,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[]}]});
const near=(a,b,t=1e-10)=>assert.ok(Math.abs(a-b)<t,`${a} ≠ ${b}`);
test('strict versioned curve is copied without losing source, units or precision',()=>{
 const c=external(),before=JSON.stringify(c),parsed=readMaterialCurve('\uFEFF'+serializeMaterialCurve(c));assert.deepEqual(parsed,c);assert.equal(JSON.stringify(c),before);parsed.points[1][1]=1;assert.equal(c.points[1][1],275);
});
test('unknown conventions, units, fields and versions are refused instead of converted',()=>{
 for(const change of [{schema_version:2},{kind:'Curve'},{units:{stress:'Pa',strain:'1'}},{units:{stress:'MPa',strain:'%'}},{units:{stress:'MPa',strain:'1',temperature:'C'}},{stress_measure:'engineering'},{strain_measure:'total_logarithmic'},{provenance:'qualified'},{test_orientation:'X'},{validated:true},{grade:undefined}])assert.throws(()=>parseMaterialCurve({...external(),...change}));
 for(const value of [null,[],true,'file'])assert.throws(()=>parseMaterialCurve(value));
});
test('the curve cannot silently choose between duplicate JSON properties, even escaped ones',()=>{
 const json=serializeMaterialCurve(external());
 for(const duplicate of [json.replace('"E_MPa": 210000','"E_MPa": 210000, "E_MPa": 1'),json.replace('"stress": "MPa"','"stress": "MPa", "\\u0073tress": "Pa"')])assert.throws(()=>readMaterialCurve(duplicate),/dupliquée/);
 const c={...external(),source:'A ": B [ { escaped \\ text'};assert.deepEqual(readMaterialCurve(serializeMaterialCurve(c)),c);
});
test('nonfinite and boolean numeric values are rejected in elastic data, scope and points',()=>{
 for(const key of ['E_MPa','poisson','temperature_C'])for(const value of [NaN,Infinity,-Infinity,true,'210000',undefined])assert.throws(()=>parseMaterialCurve({...external(),[key]:value}));
 for(const value of [NaN,Infinity,true,'3']){assert.throws(()=>parseMaterialCurve({...external(),thickness_range_mm:[value,10]}));for(const index of [0,1]){const c=external();c.points[1][index]=value;assert.throws(()=>parseMaterialCurve(c));}}
});
test('elastic stability and real specimen scope are checked, including negative Poisson values',()=>{
 for(const change of [{E_MPa:0},{E_MPa:-1},{E_MPa:Number.MIN_VALUE},{poisson:-1},{poisson:.5},{poisson:1},{thickness_range_mm:[0,10]},{thickness_range_mm:[5,3]},{temperature_C:-273.15}])assert.throws(()=>parseMaterialCurve({...external(),...change}));
 assert.equal(parseMaterialCurve({...external(),poisson:-.1}).poisson,-.1);assert.equal(parseMaterialCurve({...external(),thickness_range_mm:[3,3]}).thickness_range_mm[0],3);
});
test('an explicit initial yield point and increasing plastic strains are required',()=>{
 for(const points of [[],[[0,250]],[[.001,250],[.01,270]],[[0,250],[0,270]],[[0,250],[.02,280],[.01,290]],[[0,250],[-.01,280]],[[0,250],[.01,0]],[[0,250],[.01,200]],[[0,250],[.01,270,20]]])assert.throws(()=>parseMaterialCurve({...external(),points}));
 const plateau=parseMaterialCurve({...external(),points:[[0,250],[.1,250]]});near(stressAt(plateau,.07),250);
});
test('bounded input refuses oversized files and too many points without accepting a truncated curve',()=>{
 assert.throws(()=>readMaterialCurve(' '.repeat(curveFileLimit+1)),/volumineux/);
 assert.throws(()=>readMaterialCurve('é'.repeat(curveFileLimit/2+1)),/volumineux/);
 const c=external();c.points=Array.from({length:513},(_,i)=>[i*.001,250+i]);assert.throws(()=>parseMaterialCurve(c),/512/);c.points.pop();assert.equal(parseMaterialCurve(c).points.length,512);
 for(const text of ['{','NaN','null',JSON.stringify({...external(),E_MPa:1e309})])assert.throws(()=>readMaterialCurve(text));
});
test('interpolation follows knots and analytical linear segments without extrapolation',()=>{
 const c=external();for(const [x,y] of c.points)near(stressAt(c,x),y);
 near(stressAt(c,.005),262.5);near(stressAt(c,.025),297.5);near(stressAt(c,.07),340);
 for(const x of [-Number.EPSILON,.1000001,NaN,Infinity])assert.throws(()=>stressAt(c,x),/extrapolation/);
 const plateau={...c,points:[[0,250],[.1,250],[.2,350]]};near(stressAt(plateau,.05),250);near(stressAt(plateau,.15),300);
});
test('material identity and thickness mismatches stay explicit; comparison is deliberately exact',()=>{
 const c=external();assert.equal(assessMaterialCurve(c,context(),false).status,'declared');
 for(const change of [{grade:'Other'},{grade:'nuance de test'},{deliveryState:'Other'},{thicknessMm:.49},{thicknessMm:10.01},{thicknessMm:NaN}])assert.equal(assessMaterialCurve(c,{...context(),...change},false).status,'inconsistent');
 for(const t of [.5,10])assert.equal(assessMaterialCurve(c,{...context(),thicknessMm:t},false).status,'declared');
 assert.equal(assessMaterialCurve(c,{...context(),grade:'',deliveryState:''},false).missing.length,2);
});
test('synthetic and external data never qualify a material or a reverse bending cycle',()=>{
 const s=syntheticMaterialCurve(),c=external();
 const known={...s,test_orientation:'transverse',temperature_C:20};assert.equal(assessMaterialCurve(known,context(known),false).status,'synthetic');
 for(const curve of [s,c])for(const repeat of [false,true]){const a=assessMaterialCurve(curve,context(curve),repeat);assert.equal(a.qualification,'not_evaluated');assert.ok(a.notes.some(n=>n.includes('fissuration')));if(repeat)assert.ok(a.notes.some(n=>n.includes('insuffisante')));}
 assert.equal(assessMaterialCurve(s,context(s),false).missing.length,2);
});
test('old local dossiers migrate without a curve; new dossiers retain all points and revoke applicability',()=>{
 const legacy=emptyBendingStudy();delete legacy.materialCurve;
 assert.equal(readStudyDraft(JSON.stringify({schema_version:1,kind:'BendingStudyDraft',study:legacy})).materialCurve,null);
 assert.throws(()=>readStudyDraft(JSON.stringify({schema_version:2,kind:'BendingStudyDraft',study:legacy})));
 assert.throws(()=>readStudyDraft(JSON.stringify({schema_version:3,kind:'BendingStudyDraft',study:emptyBendingStudy()})));
 const c=external(),study={...emptyBendingStudy(),grade:c.grade,deliveryState:c.delivery_state,materialCurve:c,limitsApplicable:true};
 assert.equal(JSON.parse(serializeStudyDraft(study)).schema_version,2);
 const restored=readStudyDraft(serializeStudyDraft(study));assert.deepEqual(restored.materialCurve,c);assert.equal(restored.limitsApplicable,false);
 assert.throws(()=>readStudyDraft(JSON.stringify({schema_version:1,kind:'BendingStudyDraft',study:{...study,materialCurve:{...c,units:{stress:'Pa',strain:'1'}}}})));
});
test('attached mismatch contributes to dossier conflicts and reports every original point',()=>{
 const c=external(),d=data(),study={...emptyBendingStudy(),grade:'Wrong grade',deliveryState:c.delivery_state,materialCurve:c};
 assert.equal(assessBendingStudy(d,defaultBend(d),false,study).status,'inconsistent');
 const note=materialCurveNote(c);for(const [x,y] of c.points)assert.ok(note.includes(`${x} ; ${y}`));for(const text of ['non appliquée','aucune extrapolation','SOURCE EXTERNE DÉCLARÉE'])assert.ok(note.includes(text));
 assert.ok(materialCurveNote(syntheticMaterialCurve()).includes('SYNTHÉTIQUE'));
});
test('linear analytical corpus across elastic constants and curve scales stays finite and reversible',()=>{
 let cases=0;
 for(const E of [70000,210000])for(const poisson of [-.1,0,.3,.49])for(const stress of [1,250,1000])for(const slope of [0,500,5000])for(const end of [.001,.1,1]){
  const c=parseMaterialCurve({...external(),E_MPa:E,poisson,points:[[0,stress],[end,stress+slope*end]]});
  const before=serializeMaterialCurve(c);for(const ratio of [0,.001,.25,.5,.999,1]){const value=stressAt(c,ratio*end);near(value,stress+slope*ratio*end,1e-9);assert.ok(Number.isFinite(value));cases++;}
  assert.equal(serializeMaterialCurve(c),before);
 }
 assert.equal(cases,1296);
});
