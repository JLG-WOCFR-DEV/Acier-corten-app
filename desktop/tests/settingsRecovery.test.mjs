import {test} from 'node:test';
import assert from 'node:assert/strict';
import {makeEditingCopy,readEditingCopy,editingStatus,editingKey} from '../src/settingsRecovery.ts';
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
