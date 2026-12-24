import test from 'node:test';
import assert from 'node:assert/strict';
import {readdirSync} from 'node:fs';
import {createMaterialAssets} from '../src/services/materialAssets.ts';

test('material assets read only the published files, from the app origin, within their size limit',async()=>{
 const asked=[];
 const read=createMaterialAssets({read:async(path)=>{asked.push(path);return path.endsWith('patina-color.webp')?{status:200,body:new TextEncoder().encode('ok').buffer}:path.endsWith('studio.hdr')?{status:200,body:new ArrayBuffer(5*1024*1024)}:{status:404,body:new ArrayBuffer(0)};}},'/app/');
 assert.equal(new TextDecoder().decode(await read('patina-color.webp')),'ok');
 assert.deepEqual(asked,['/app/materials/patina-color.webp']);
 for(const name of ['../secret.json','patina-color.png','http://evil/patina-color.webp','copper-color.webp','place-beach.webp','figure-seated.glb'])
  await assert.rejects(read(name),error=>error.operation==='material_asset'&&error.code==='resource_contract');
 assert.equal(asked.length,1,'refused names never reach the network');
 await assert.rejects(read('studio.hdr'),error=>error.code==='resource_contract');
 await assert.rejects(read('rust-hrm.jpg'),error=>error.code==='resource_unavailable');
});
test('every file the build script publishes is a name the service accepts',async()=>{
 const published=readdirSync(new URL('../public/materials/',import.meta.url)).filter(name=>!/\.(json|md)$/.test(name));
 assert.equal(published.length,30);
 const read=createMaterialAssets({read:async()=>({status:200,body:new ArrayBuffer(1)})},'/');
 for(const name of published)await read(name);
});
