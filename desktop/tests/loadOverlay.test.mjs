import {test} from 'node:test';
import assert from 'node:assert/strict';
import {overlaySymbols} from '../src/loadOverlay.ts';
const context={status:'available',support_segments_mm:[[[0,0,0],[100,0,0]]],anchors:[{position_mm:[0,0,0],dofs:[1,2,3]}],pressure_MPa:.1,pressure_points_mm:[[20,30,0]],gravity_force_N:[0,-4,0],centroid_mm:[50,100,0]};
const data={width_mm:100,height_mm:200,thickness_mm:3,load_context:context};
test('overlay centers X/Y exactly once, preserves signed Z pressure and oriented gravity',()=>{
 const symbols=overlaySymbols(data);
 assert.deepEqual(symbols.segments,[[[-50,-100,0],[50,-100,0]]]);
 assert.deepEqual(symbols.anchors[0].position_mm,[-50,-100,0]);
 assert.deepEqual(symbols.arrows[0].origin.slice(0,2),[-30,-70]);assert.deepEqual(symbols.arrows[0].direction,[0,0,1]);assert.equal(symbols.arrows[0].origin[2]+symbols.arrows[0].length,-1.5);
 assert.deepEqual(symbols.arrows[1].direction,[0,-1,0]);
 const inverted=overlaySymbols({...data,load_context:{...context,pressure_MPa:-.1}});
 assert.equal(inverted.arrows[0].origin[2]-inverted.arrows[0].length,1.5);assert.deepEqual(inverted.arrows[0].direction,[0,0,-1]);
});
test('zero gravity creates no fake arrow from reference weight, old payload has no inferred symbols',()=>{
 assert.equal(overlaySymbols({...data,weight_N:99,load_context:{...context,pressure_MPa:0,gravity_force_N:[0,0,0]}}).arrows.length,0);
 assert.equal(overlaySymbols({...data,load_context:undefined}),null);
 assert.equal(overlaySymbols({...data,load_context:{status:'unavailable'}}),null);
});
