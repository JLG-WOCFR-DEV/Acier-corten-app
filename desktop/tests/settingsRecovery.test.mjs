import {test} from 'node:test';
import assert from 'node:assert/strict';
import {makeEditingCopy,readEditingCopy,editingStatus,editingKey,copyOf,abandonedCopies} from '../src/settingsRecoveryModel.ts';
const project={settings:{thickness_mm:3},mechanical:{loads:{pressure_MPa:0.1,gravity_m_s2:[0,0,0]},yield:null},raster:{threshold:128,invert:false}};
const base='a'.repeat(64),id='01234567-0123-0123-0123-012345678901';
test('blank numeric edits survive JSON without changing the saved project',()=>{
 const edited=structuredClone(project);edited.settings.thickness_mm=NaN;
 const copy=readEditingCopy(JSON.stringify(makeEditingCopy(edited,base,id,1)),project);
 assert.equal(copy.values.settings.thickness_mm,null);assert.equal(project.settings.thickness_mm,3);assert.equal(editingStatus(copy,project,base),'recoverable');
 assert.equal(editingStatus(copy,project,'b'.repeat(64)),'conflict');
 assert.notEqual(editingKey('/project-a'),editingKey('/project-b'));
});
test('saved settings resolve a copy, while foreign versions and malformed structures are refused',()=>{
 const copy=makeEditingCopy(project,base,id,1);assert.equal(editingStatus(copy,project,base),'applied');
 for(const change of [{schema_version:99},{id:'../foreign'},{sequence:0},{values:{}},{values:{...copy.values,settings:{thickness_mm:'1'}}}])assert.throws(()=>readEditingCopy(JSON.stringify({...copy,...change}),project));
 assert.throws(()=>readEditingCopy('{',project));assert.equal(readEditingCopy(null,project),null);
});
test('material density follows the same normalization as explicit project saving',()=>{
 const edited={...project,settings:{thickness_mm:3,density_kg_m3:7850},mechanical:{material:{density_kg_m3:8000}}};
 const copy=makeEditingCopy(edited,base,id,1);
 assert.equal(copy.values.settings.density_kg_m3,8000);
 assert.equal(editingStatus(copy,{...edited,settings:{...edited.settings,density_kg_m3:8000}},base),'applied');
});
test('known optional mechanical settings recover against historical projects and vice versa',()=>{
 const saved={...project,mechanical:{...project.mechanical,mesh:{size_mm:50}}};
 const edited=structuredClone(saved);
 Object.assign(edited.mechanical.mesh,{contour_order:'canonical_v1',size_source_policy:'background_field'});
 edited.mechanical.aster_postprocessing='force';
 const copy=readEditingCopy(JSON.stringify(makeEditingCopy(edited,base,id,1)),saved);
 assert.equal(copy.values.mechanical.mesh.contour_order,'canonical_v1');
 assert.equal(copy.values.mechanical.aster_postprocessing,'force');
 assert.equal(editingStatus(copy,saved,base),'recoverable');
 assert.deepEqual(saved.mechanical.mesh,{size_mm:50});
 const old=readEditingCopy(JSON.stringify(makeEditingCopy(saved,base,id,2)),edited);
 assert.deepEqual(old.values.mechanical.mesh,{size_mm:50});
});
test('optional fields do not permit unknown keys, missing required data or invalid modes',()=>{
 const saved={...project,mechanical:{...project.mechanical,mesh:{size_mm:50}}};
 const invalid=[{contour_order:'automatic'},{contour_order:null},{contour_order:true},{future_setting:'x'}];
 for(const change of invalid){
  const edited=structuredClone(saved);Object.assign(edited.mechanical.mesh,change);
  assert.throws(()=>readEditingCopy(JSON.stringify(makeEditingCopy(edited,base,id,1)),saved));
 }
 for(const change of [e=>delete e.mechanical.mesh.size_mm,e=>e.mechanical.aster_postprocessing='other',e=>e.settings.contour_order='canonical_v1']){
  const edited=structuredClone(saved);change(edited);
  assert.throws(()=>readEditingCopy(JSON.stringify(makeEditingCopy(edited,base,id,1)),saved));
 }
});
test('saving names the copy of its own entry, never the one another session left',()=>{
 const edited={...project,settings:{thickness_mm:5}},raw=JSON.stringify(makeEditingCopy(edited,base,id,3));
 assert.equal(copyOf(raw,edited),id);
 assert.equal(copyOf(raw,project),undefined);
 for(const none of [null,'{','{}'])assert.equal(copyOf(none,edited),undefined);
});
test('abandoning closes its own copy and the one it was restored from, never the copy of another session',()=>{
 const other='11111111-0123-0123-0123-012345678901',copy=makeEditingCopy(project,base,id,1);
 assert.deepEqual(abandonedCopies(copy,id,''),[id]);
 assert.deepEqual(abandonedCopies(copy,id,other),[id,other]);
 assert.deepEqual(abandonedCopies(copy,other,''),[]);
 assert.deepEqual(abandonedCopies(null,id,''),[]);
});
