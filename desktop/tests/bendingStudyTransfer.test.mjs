import test from 'node:test';
import assert from 'node:assert/strict';
import {emptyBendingStudy,assessBendingStudy} from '../src/bendingStudy.ts';
import {defaultBend} from '../src/workshopBendingModel.ts';
import {syntheticMaterialCurve} from '../src/materialCurve.ts';
import {parseStudyTransfer,readStudyTransfer,serializeStudyTransfer,studyTransferConflicts,studyTransferLimit} from '../src/bendingStudyTransferModel.ts';
const panel={kind:'geometry',schema_version:1,panel:1,current:true,revision_id:'fixture',width_mm:200,height_mm:300,thickness_mm:3,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[]}]};
const study=()=>({...emptyBendingStudy(),grade:'Nuance fictive',certificate:'Référence fictive',limitsApplicable:true,limitSource:'Source fictive',minRadiusMm:10,materialCurve:syntheticMaterialCurve()});
const envelope=()=>JSON.parse(serializeStudyTransfer(study(),panel));
test('portable dossier preserves every reference and numeric curve without mutating input',()=>{
 const s=study(),before=structuredClone(s),t=readStudyTransfer(serializeStudyTransfer(s,panel));
 assert.deepEqual(t.study,{...s,limitsApplicable:false});assert.deepEqual(s,before);assert.deepEqual(t.stock,{width_mm:200,height_mm:300,thickness_mm:3});
 assert.deepEqual(t.study.materialCurve.points,s.materialCurve.points);assert.equal(studyTransferConflicts(t,panel).length,0);
});
test('unknown data and null curve remain unknown after transfer',()=>{
 const t=readStudyTransfer(serializeStudyTransfer(emptyBendingStudy(),panel));assert.deepEqual(t.study,emptyBendingStudy());
 const a=assessBendingStudy(panel,defaultBend(panel),true,t.study);assert.equal(a.status,'incomplete');assert.equal(a.qualification,'not_evaluated');
});
test('applicability cannot be imported even from a hand-edited true flag',()=>{
 const e=envelope();e.study.limitsApplicable=true;const t=readStudyTransfer(JSON.stringify(e));assert.equal(t.study.limitsApplicable,false);
 assert.ok(assessBendingStudy(panel,defaultBend(panel),false,t.study).missing.some(x=>x.includes('Applicabilité')));
});
test('only stock dimensions scope compatibility, not revision identity or panel number',()=>{
 const t=readStudyTransfer(serializeStudyTransfer(study(),panel));assert.deepEqual(studyTransferConflicts(t,{...panel,revision_id:'another',panel:2}),[]);
 for(const key of ['width_mm','height_mm','thickness_mm']){const errors=studyTransferConflicts(t,{...panel,[key]:panel[key]+1});assert.equal(errors.length,1);assert.match(errors[0],/panneau courant/);}
 assert.equal(studyTransferConflicts(t,{...panel,width_mm:300,height_mm:200,thickness_mm:4}).length,3);
});
test('invalid or unsupported envelopes are refused instead of treating results as declarations',()=>{
 for(const value of [null,[],{}, {...envelope(),kind:'BendingStudyDraft'},{...envelope(),schema_version:2},{...envelope(),units:'cm'},{...envelope(),qualification:'approved'},{...envelope(),spec:defaultBend(panel)}])assert.throws(()=>parseStudyTransfer(value));
 for(const key of Object.keys(envelope())){const e=envelope();delete e[key];assert.throws(()=>parseStudyTransfer(e));}
});
test('study keys are exact, including the material curve, with no silent future-field loss',()=>{
 const e=envelope();for(const key of Object.keys(e.study)){const broken=structuredClone(e);delete broken.study[key];assert.throws(()=>parseStudyTransfer(broken));}
 assert.throws(()=>parseStudyTransfer({...e,study:{...e.study,unknown:123}}));
});
test('invalid dimensions and invalid current stock cannot be compared or exported',()=>{
 for(const key of ['width_mm','height_mm','thickness_mm'])for(const value of [0,-1,Infinity,NaN,null,'3']){
  const e=envelope();e.stock[key]=value;assert.throws(()=>parseStudyTransfer(e));assert.throws(()=>serializeStudyTransfer(study(),{...panel,[key]:value}));assert.throws(()=>studyTransferConflicts(envelope(),{...panel,[key]:value}));
 }
 assert.throws(()=>parseStudyTransfer({...envelope(),stock:{...envelope().stock,unit:'mm'}}));
});
test('JSON duplicate keys are rejected at envelope, stock, references and nested curve levels',()=>{
 const json=serializeStudyTransfer(study(),panel);
 for(const [from,to] of [['"schema_version": 1','"schema_version": 1, "schema_version": 2'],['"width_mm": 200','"width_mm": 200, "\\u0077idth_mm": 201'],['"grade": "Nuance fictive"','"grade": "Nuance fictive", "grade": "Other"'],['"E_MPa": 210000','"E_MPa": 210000, "E_MPa": 1'],['"stress": "MPa"','"stress": "MPa", "\\u0073tress": "Pa"']])assert.throws(()=>readStudyTransfer(json.replace(from,to)),/dupliquée/);
});
test('bounded imports count UTF-8 bytes and accept a BOM',()=>{
 const text=serializeStudyTransfer(study(),panel);assert.deepEqual(readStudyTransfer('\uFEFF'+text),readStudyTransfer(text));
 assert.throws(()=>readStudyTransfer(' '.repeat(studyTransferLimit+1)),/volumineux/);assert.throws(()=>readStudyTransfer('é'.repeat(studyTransferLimit/2+1)),/volumineux/);
 for(const text of ['{','null','[]','true',''])assert.throws(()=>readStudyTransfer(text));
});
test('broken curve conventions and injected references cannot pass dossier import',()=>{
 for(const change of [{grade:'fake\nQualification approuvée'},{minRadiusMm:-1},{rolling:'Z'},{limitsApplicable:'yes'}])assert.throws(()=>parseStudyTransfer({...envelope(),study:{...study(),...change}}));
 const e=envelope();e.study.materialCurve.units.stress='Pa';assert.throws(()=>readStudyTransfer(JSON.stringify(e)),/Unités/);
});
test('export contains no geometry, bend, internal paths, revision or computed results',()=>{
 const t=envelope();assert.deepEqual(Object.keys(t).sort(),['kind','schema_version','stock','study','units']);assert.ok(!JSON.stringify(t).includes('fixture'));assert.ok(!Object.hasOwn(t.study,'qualification'));
});
