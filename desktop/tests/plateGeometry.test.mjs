import {test} from 'node:test';
import assert from 'node:assert/strict';
import {BufferGeometry} from 'three';
import {solidGeometry,resultGeometry,stressColor,solidKey,cachedSolidGeometry} from '../src/plateGeometry.ts';

const base={kind:'geometry',width_mm:10,height_mm:20,thickness_mm:2,mass_kg:.003,weight_N:.029,
 polygons:[{outer:[[0,0],[10,0],[10,20],[0,20]],holes:[[[4,5],[6,5],[6,15],[4,15]]]}]};

test('cache distinguishes sub-hundredth-millimetre contour changes and exact physical inputs',()=>{
 const changed=structuredClone(base);changed.polygons[0].outer[1][0]=9.996;
 assert.notEqual(solidKey(base),solidKey(changed));
 for(const update of [{width_mm:10.0001},{height_mm:20.0001},{thickness_mm:2.0001},
   {polygons:[{...base.polygons[0],holes:[]}]}])assert.notEqual(solidKey(base),solidKey({...base,...update}));
 const first=cachedSolidGeometry(base),next=cachedSolidGeometry(changed),fresh=solidGeometry(changed);
 assert.deepEqual(next.getAttribute('position').array,fresh.getAttribute('position').array);
 assert.notDeepEqual(first.getAttribute('position').array,next.getAttribute('position').array);
 first.getAttribute('position').array.fill(0);first.dispose();
 const untouched=cachedSolidGeometry(base),expected=solidGeometry(base);
 assert.deepEqual(untouched.getAttribute('position').array,expected.getAttribute('position').array);
 for(const g of [next,fresh,untouched,expected])g.dispose();
});

test('bounded cache disposes evicted originals and keeps independent caller copies',()=>{
 const original=BufferGeometry.prototype.dispose,disposed=[],copies=[];
 BufferGeometry.prototype.dispose=function(){disposed.push(this);return original.call(this);};
 try {
   for(let i=0;i<5;i++)copies.push(cachedSolidGeometry({...base,thickness_mm:100+i}));
   assert.ok(disposed.length>=2);
   assert.ok(disposed.every(g=>!copies.includes(g)));
   copies.forEach((g,i)=>{g.computeBoundingBox();assert.equal(g.boundingBox.max.z-g.boundingBox.min.z,100+i);});
 } finally {BufferGeometry.prototype.dispose=original;copies.forEach(g=>g.dispose());}
});

test('extrusion preserves the hole, physical thickness and volume',()=>{
 const g=solidGeometry(base),p=g.getAttribute('position');g.computeBoundingBox();
 assert.equal(g.boundingBox.max.z-g.boundingBox.min.z,2);
 let topArea=0,volume=0;
 for(let i=0;i<p.count;i+=3){
  const a=[p.getX(i),p.getY(i),p.getZ(i)],b=[p.getX(i+1),p.getY(i+1),p.getZ(i+1)],c=[p.getX(i+2),p.getY(i+2),p.getZ(i+2)];
  volume+=(a[0]*(b[1]*c[2]-b[2]*c[1])+a[1]*(b[2]*c[0]-b[0]*c[2])+a[2]*(b[0]*c[1]-b[1]*c[0]))/6;
  if(a[2]===1&&b[2]===1&&c[2]===1)topArea+=Math.abs((b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0]))/2;
 }
 assert.equal(topArea,180);assert.ok(Math.abs(volume-360)<1e-8);g.dispose();
});

const result={...base,kind:'result',positions_mm:[[0,0,0],[10,0,0],[0,20,0],[10,20,0]],triangles:[[0,1,2],[2,1,3]],
 displacements_mm:[[0,0,0],[0,0,.1],[0,0,.1],[0,0,.2]],
 stress:{location:'element_envelope',element_MPa:[2,9],max_MPa:9}};

test('element envelopes stay discontinuous and no wall is added on interior edges',()=>{
 const {faces,walls}=resultGeometry(result);
 assert.deepEqual(Array.from(faces.getAttribute('stress').array),[...Array(6).fill(2),...Array(6).fill(9)]);
 assert.equal(walls.getAttribute('position').count,4*6); // Only four perimeter edges, not shared diagonal.
 assert.equal(faces.getAttribute('position').getZ(0),1);assert.equal(faces.getAttribute('position').getZ(3),-1);
 faces.dispose();walls.dispose();
});

test('deformation changes coordinates only, preserving stress and actual thickness',()=>{
 const a=resultGeometry(result),b=resultGeometry(result,100);
 assert.deepEqual(a.faces.getAttribute('stress').array,b.faces.getAttribute('stress').array);
 assert.equal(b.faces.getAttribute('position').getZ(1),11);
 assert.equal(b.faces.getAttribute('position').getZ(1)-b.faces.getAttribute('position').getZ(4),2);
 for(const o of [a,b]){o.faces.dispose();o.walls.dispose();}
});

test('distinct DKT faces are retained and zero stress has a finite color',()=>{
 const data={...result,stress:{location:'node_faces',top_MPa:[1,2,3,4],bottom_MPa:[5,6,7,8],max_MPa:8}};
 const {faces,walls}=resultGeometry(data);
 assert.deepEqual(Array.from(faces.getAttribute('stress').array).slice(0,6),[1,2,3,7,6,5]);
 assert.ok(stressColor(0,0).toArray().every(Number.isFinite));faces.dispose();walls.dispose();
});

test('yield ratio colors use supplied strength without changing stress or geometry',async()=>{
 const {ratioColor}=await import('../src/plateGeometry.ts');
 const data={...result,model_assessment:{yield:{strength_MPa:4,ratio:9/4}}};
 const ordinary=resultGeometry(data),ratio=resultGeometry(data,0,true);
 assert.deepEqual(ordinary.faces.getAttribute('position').array,ratio.faces.getAttribute('position').array);
 assert.deepEqual(ordinary.faces.getAttribute('stress').array,ratio.faces.getAttribute('stress').array);
 const got=Array.from(ratio.faces.getAttribute('color').array).slice(0,3),expected=ratioColor(.5).toArray();
 got.forEach((v,i)=>assert.ok(Math.abs(v-expected[i])<1e-6));
 assert.deepEqual(ratioColor(3).toArray(),ratioColor(2).toArray());
 data.model_assessment.yield.ratio=null;
 const missing=resultGeometry(data,0,true);
 assert.deepEqual(ordinary.faces.getAttribute('color').array,missing.faces.getAttribute('color').array);
 for(const o of [ordinary,ratio,missing]){o.faces.dispose();o.walls.dispose();}
});

test('a shared color scale changes only colors, including a zero maximum',()=>{
 const local=resultGeometry(result),shared=resultGeometry(result,0,false,100),zero=resultGeometry(result,0,false,0);
 assert.deepEqual(local.faces.getAttribute('stress').array,shared.faces.getAttribute('stress').array);
 assert.deepEqual(local.faces.getAttribute('position').array,shared.faces.getAttribute('position').array);
 assert.notDeepEqual(local.faces.getAttribute('color').array,shared.faces.getAttribute('color').array);
 assert.ok(Array.from(zero.faces.getAttribute('color').array).every(Number.isFinite));
 assert.deepEqual(zero.faces.getAttribute('stress').array,local.faces.getAttribute('stress').array);
 for(const o of [local,shared,zero]){o.faces.dispose();o.walls.dispose();}
});

test('re-rendering the same view reuses its ring key without serialising the contours again',()=>{
 const rings=Array.from({length:2000},(_,i)=>[[i,0],[i+.5,0],[i+.5,1],[i,1]]);
 const big={...base,width_mm:3000,polygons:[{outer:[[0,0],[3000,0],[3000,20],[0,20]],holes:rings}]};
 const first=solidKey(big);
 const original=JSON.stringify,lengths=[];
 JSON.stringify=function(...args){const text=original.apply(this,args);lengths.push(text.length);return text;};
 try{
  assert.equal(solidKey(big),first);
  assert.notEqual(solidKey({...big,thickness_mm:3}),first);
 }finally{JSON.stringify=original;}
 // Only the three physical scalars were serialised again, never the 2 000 rings.
 assert.equal(lengths.length,2);
 assert.ok(lengths.every(n=>n<40));
});
