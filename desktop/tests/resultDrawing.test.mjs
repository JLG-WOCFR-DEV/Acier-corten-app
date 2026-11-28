import {test} from 'node:test';
import assert from 'node:assert/strict';
import {resultOutline} from '../src/resultDrawingModel.ts';
const plate={kind:'result',width_mm:10,height_mm:20,positions_mm:[[0,0,0],[10,0,0],[10,20,0],[0,20,0],[3,5,0],[7,5,0],[7,15,0],[3,15,0]],triangles:[[0,1,5],[0,5,4],[1,2,6],[1,6,5],[2,3,7],[2,7,6],[3,0,4],[3,4,7]]};
test('recorded mesh yields outer and inner rings with SVG Y conversion and no internal edges',()=>{
 const outline=resultOutline(plate);
 assert.equal((outline.match(/M/g)||[]).length,2);assert.equal((outline.match(/Z/g)||[]).length,2);
 for(const point of ['0,20','10,20','10,0','0,0','3,15','7,15','7,5','3,5'])assert.ok(outline.includes(point));
 assert.equal((outline.match(/L/g)||[]).length,6);
 // Displacements are deliberately ignored: this view is explicitly undeformed.
 assert.equal(resultOutline({...plate,displacements_mm:plate.positions_mm.map(()=>[1,2,3])}),outline);
});
test('missing and nonmanifold meshes are refused without an unrelated geometry fallback',()=>{
 for(const invalid of [{kind:'geometry'},{...plate,triangles:[[0,1,88]]},{...plate,triangles:[[0,0,1]]},{...plate,triangles:[...plate.triangles,plate.triangles[0]]},{...plate,positions_mm:[[NaN,0,0],...plate.positions_mm.slice(1)]}])assert.equal(resultOutline(invalid),null);
});
