import test from 'node:test';
import assert from 'node:assert/strict';
import {assessBendingStudy,bendingStudyNote,emptyBendingStudy,parseBendingStudy,readStudyDraft,serializeStudyDraft,studyStorageKey} from '../src/bendingStudy.ts';
import {defaultBend} from '../src/workshopBendingModel.ts';
const panel=()=>({kind:'geometry',schema_version:1,panel:1,current:true,revision_id:'rev-1',width_mm:200,height_mm:300,thickness_mm:3,polygons:[{outer:[[0,0],[200,0],[200,300],[0,300]],holes:[]}]});
const filled=()=>({...emptyBendingStudy(),grade:'Nuance fictive',deliveryState:'Fictif',certificate:'Coupon synthétique',rolling:'X',edges:'Ébavurés (fictif)',curveSource:'Essai synthétique A',method:'air',dieOpeningMm:30,punchRadiusMm:2,toolSource:'Plan fictif T'});
const assess=(study,repeat=false,data=panel(),spec=defaultBend(data))=>assessBendingStudy(data,spec,repeat,study);
test('unknown material and tooling stay incomplete and never qualified',()=>{
 const a=assess(emptyBendingStudy());assert.equal(a.status,'incomplete');assert.equal(a.missing.length,10);assert.equal(a.qualification,'not_evaluated');assert.ok(a.notes.some(x=>x.includes('non évalués')));
 const complete=assess(filled());assert.equal(complete.status,'documented');assert.equal(complete.qualification,'not_evaluated');assert.equal(complete.errors.length,0);
});
test('reverse cycles require their own cyclic and crack-test references',()=>{
 const single=filled(),repeat=assess(single,true);assert.equal(repeat.status,'incomplete');assert.equal(repeat.missing.length,2);
 assert.equal(assess({...single,cyclicSource:'Cycle A'},true).missing.length,1);
 assert.equal(assess({...single,cyclicSource:'Cycle A',damageSource:'Fissuration A'},true).status,'documented');
 assert.ok(repeat.notes.some(x=>x.includes('ne qualifie pas')));
});
test('unreferenced or inapplicable limits cannot produce a comparison verdict',()=>{
 const base={...filled(),minRadiusMm:20,minFlangeMm:120};
 for(const study of [base,{...base,limitSource:'Source A'},{...base,limitsApplicable:true}]){const a=assess(study);assert.equal(a.status,'incomplete');assert.equal(a.errors.length,0);assert.ok(a.notes.some(x=>x.startsWith('Limites non comparées')));}
 const confirmed=assess({...base,limitSource:'Source A',limitsApplicable:true});assert.equal(confirmed.status,'inconsistent');assert.equal(confirmed.errors.length,2);
});
test('declared limits detect strict violations and accept equality without workshop approval',()=>{
 const s={...filled(),minRadiusMm:6,minFlangeMm:100,limitSource:'Source fictive',limitsApplicable:true};
 assert.equal(assess(s).status,'documented');assert.equal(assess({...s,minRadiusMm:6.01}).status,'inconsistent');
 const d=panel(),spec={...defaultBend(d),axis:'horizontal',positionMm:50};assert.ok(assess(s,false,d,spec).errors.some(x=>x.includes('axe/bord')));
 assert.ok(assess(s).notes.some(x=>x.includes('support réel')));assert.equal(assess(s).qualification,'not_evaluated');
});
test('rolling orientation is resolved against either fold axis without a strength extrapolation',()=>{
 const d=panel();for(const axis of ['vertical','horizontal'])for(const rolling of ['X','Y']){const a=assess({...filled(),rolling},false,d,{...defaultBend(d),axis});const parallel=(axis==='vertical'&&rolling==='Y')||(axis==='horizontal'&&rolling==='X');assert.ok(a.notes.includes(`Axe du pli ${parallel?'parallèle':'perpendiculaire'} au sens de laminage déclaré.`));}
});
test('tool radius is distinct from target radius and process descriptions are not interchangeable',()=>{
 for(const method of ['air','bottoming','coining']){const s={...filled(),method,punchRadiusMm:0};assert.equal(assess(s).status,'documented');assert.equal(assess(s).notes.some(x=>x.includes('équivalence')),method!=='air');}
 assert.equal(assess({...filled(),punchRadiusMm:200}).status,'documented'); // no assumed radius equality or universal die/thickness formula
});
test('nonfinite, negative and forbidden zero input cannot become a documented dossier',()=>{
 for(const key of ['dieOpeningMm','punchRadiusMm','minRadiusMm','minFlangeMm'])for(const value of [NaN,Infinity,-Infinity,-1,...(key==='punchRadiusMm'?[]:[0])]){const s={...filled(),[key]:value};assert.equal(assess(s).status,'inconsistent');assert.throws(()=>serializeStudyDraft(s));}
});
test('geometric failures and holes remain visible alongside fully declared data',()=>{
 const d=panel();d.polygons[0].holes=[[[95,10],[105,10],[105,30],[95,30]]];assert.ok(assess(filled(),false,d).notes.some(x=>x.includes('ajour')));
 assert.equal(assess(filled(),false,d,{...defaultBend(d),radiusMm:1000}).status,'inconsistent');
});
test('a zero rotation stays available geometrically but cannot document a bending operation',()=>{const d=panel();assert.equal(assess(filled(),false,d,{...defaultBend(d),angleDeg:0}).status,'inconsistent');});
test('versioned local dossier survives roundtrip and rejects corrupt or incompatible storage',()=>{
 const s={...filled(),grade:'  Fictif  ',minRadiusMm:5,limitSource:'Note atelier',limitsApplicable:true};const before=JSON.stringify(s),restored=readStudyDraft(serializeStudyDraft(s));assert.equal(restored.grade,'Fictif');assert.equal(JSON.stringify(s),before);assert.equal(restored.punchRadiusMm,2);assert.equal(restored.limitsApplicable,false);assert.deepEqual(readStudyDraft(null),emptyBendingStudy());
 for(const text of ['{','null','[]',JSON.stringify({schema_version:3,kind:'BendingStudyDraft',study:s}),JSON.stringify({schema_version:1,kind:'Other',study:s}),'x'.repeat(30001)])assert.throws(()=>readStudyDraft(text));
 for(const change of [{grade:'x\nDossier validé'},{grade:'x'.repeat(2001)},{grade:42},{method:'toString'},{method:'other'},{rolling:'Z'},{limitsApplicable:'yes'},{dieOpeningMm:'30'},{grade:undefined}])assert.throws(()=>parseBendingStudy({...s,...change}));
});
test('applicability is never reused from a stored session with different bend settings',()=>{const s={...filled(),minRadiusMm:20,limitSource:'Source A',limitsApplicable:true};const stored=JSON.stringify({schema_version:1,kind:'BendingStudyDraft',study:s});assert.equal(readStudyDraft(stored).limitsApplicable,false);assert.equal(assess(readStudyDraft(stored)).status,'incomplete');assert.equal(JSON.parse(serializeStudyDraft(s)).study.limitsApplicable,false);});
test('local draft is scoped to saved revision, panel and stock dimensions',()=>{
 const d=panel(),key=studyStorageKey(d);assert.ok(key);
 for(const change of [{revision_id:'rev-2'},{panel:2},{thickness_mm:4},{width_mm:201},{height_mm:301}])assert.notEqual(studyStorageKey({...d,...change}),key);
 assert.equal(studyStorageKey({...d,current:false}),null);assert.equal(studyStorageKey({...d,revision_id:undefined}),null);
});
test('workshop dossier exports references, missing information and explicit non-assessment',()=>{
 const d=panel(),s={...filled(),cyclicSource:'Cycle source',minRadiusMm:20,limitSource:'Déclaration atelier',limitsApplicable:true};
 const note=bendingStudyNote(d,defaultBend(d),true,s);for(const text of ['Cycle source','Déclaration atelier','Incohérence :','À recueillir : Référence des essais de fissuration','aucun calcul','non évalués'])assert.ok(note.toLowerCase().includes(text.toLowerCase()),text);
 const complete=bendingStudyNote(d,defaultBend(d),false,filled());assert.ok(complete.includes('références non vérifiées'));assert.ok(!complete.includes('sans casse'));
});
