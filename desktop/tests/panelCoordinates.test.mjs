import {test} from 'node:test';
import assert from 'node:assert/strict';
import {screenToPanel} from '../src/panelCoordinates.ts';

const frame={left:10,top:20,width:200,height:400,panelWidthMm:100,panelHeightMm:200,zoom:1,panX:0,panY:0};

test('corners and center use SVG Y down and the selected panel',()=>{
 const corner=screenToPanel(10,20,frame,2),opposite=screenToPanel(210,420,frame,2),center=screenToPanel(110,220,frame,2);
 assert.deepEqual([corner.x,corner.y,corner.panel],[0,0,2]);
 assert.deepEqual([opposite.x,opposite.y],[100,200]);
 assert.deepEqual([center.x,center.y,center.mechanicalY],[50,100,100]);
});

test('edges and a hole stay on the selected panel when the view is zoomed',()=>{
 const top=screenToPanel(110,20,frame,2),right=screenToPanel(210,220,frame,1);
 assert.deepEqual([top.x,top.y,top.panel],[50,0,2]);
 assert.deepEqual([right.x,right.y,right.panel],[100,100,1]);
 const hole=screenToPanel(110,220,{...frame,zoom:2,panX:0,panY:0},3);
 assert.equal(hole.panel,3);
 assert.ok(Math.abs(hole.x-50)<1e-9&&Math.abs(hole.y-100)<1e-9);
});

test('zoom and pan stay inside one panel and reject outside points',()=>{
 const zoomed={...frame,zoom:2};
 assert.deepEqual([screenToPanel(110,220,zoomed,1).x,screenToPanel(110,220,zoomed,1).y],[50,100]);
 assert.equal(screenToPanel(9,20,zoomed,1),null);
 const panned={...frame,panX:50,panY:-20};
 const moved=screenToPanel(160,200,panned,3);
 assert.equal(moved.panel,3);
 assert.ok(Math.abs(moved.x-50)<1e-9&&Math.abs(moved.y-100)<1e-9);
});
