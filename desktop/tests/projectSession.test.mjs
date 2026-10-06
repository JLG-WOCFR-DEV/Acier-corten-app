import {test} from 'node:test';
import assert from 'node:assert/strict';
import {adoptProject,currentProjectContext,editProjectConfig,emptyProjectSession,projectContext} from '../src/projectSession.ts';
const snapshot=(path,thickness=3)=>({path,project:{settings:{thickness_mm:thickness}},runs:[]});
test('a project creates an independent editable copy',()=>{
 const value=snapshot('A');const state=adoptProject(emptyProjectSession(),value);state.config.settings.thickness_mm=9;
 assert.equal(value.project.settings.thickness_mm,3);assert.equal(state.unsaved,false);
});
test('a late response for A cannot replace the selected B',()=>{
 const a=adoptProject(emptyProjectSession(),snapshot('A'));const captured=projectContext(a);
 const b=adoptProject(a,snapshot('B'));assert.equal(adoptProject(b,snapshot('A'),captured),b);assert.equal(currentProjectContext(b,captured),false);
});
test('edits made during saving survive the new recorded snapshot and stay unsaved',()=>{
 const state=adoptProject(emptyProjectSession(),snapshot('A'));const context=projectContext(state);
 const edited=editProjectConfig(state,{settings:{thickness_mm:7}});const after=adoptProject(edited,snapshot('A',4),context);
 assert.equal(after.data.project.settings.thickness_mm,4);assert.equal(after.config.settings.thickness_mm,7);assert.equal(after.unsaved,true);
});
test('a new project loading cannot discard edits made in the current copy',()=>{
 const a=adoptProject(emptyProjectSession(),snapshot('A'));const captured=projectContext(a);const edited=editProjectConfig(a,{settings:{thickness_mm:7}});
 assert.equal(adoptProject(edited,snapshot('B'),captured),edited);
});
test('explicit saving without a later edit adopts the saved configuration',()=>{
 const a=adoptProject(emptyProjectSession(),snapshot('A'));const edited={...editProjectConfig(a,{settings:{thickness_mm:7}}),unsaved:true};
 const result=adoptProject(edited,snapshot('A',7),projectContext(edited));assert.equal(result.unsaved,false);assert.equal(result.config.settings.thickness_mm,7);
});
