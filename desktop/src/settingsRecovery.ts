type Data=Record<string,any>;
export type EditingCopy={schema_version:1;id:string;sequence:number;base_sha256:string;values:Data;saved_utc:string};
export const editingValues=(project:Data)=>({settings:project.settings,mechanical:project.mechanical,raster:project.raster});
export const editingKey=(path:string)=>'oxypanel.editing:'+path;
function shape(value:any,template:any):boolean{
 if(Array.isArray(template))return Array.isArray(value)&&value.length===template.length&&value.every((v,i)=>shape(v,template[i]));
 if(template!==null&&typeof template==='object')return !!value&&typeof value==='object'&&!Array.isArray(value)&&Object.keys(value).length===Object.keys(template).length&&Object.keys(template).every(key=>Object.hasOwn(value,key)&&shape(value[key],template[key]));
 if(value===null)return template===null||typeof template==='number';
 if(typeof value==='number')return Number.isFinite(value)&&(template===null||typeof template==='number');
 if(typeof value==='string')return value.length<=8192&&(template===null||typeof template==='string');
 return typeof value==='boolean'&&typeof template==='boolean';
}
export function readEditingCopy(raw:string|null,project:Data):EditingCopy|null{
 if(raw===null)return null;
 if(raw.length>131072)throw Error('Copie locale trop volumineuse.');
 const copy=JSON.parse(raw);
 if(copy?.schema_version!==1||!/^[a-f0-9-]{36}$/.test(copy.id)||!/^[a-f0-9]{64}$/.test(copy.base_sha256)||!Number.isInteger(copy.sequence)||copy.sequence<1||typeof copy.saved_utc!=='string'||!shape(copy.values,editingValues(project)))throw Error('Copie locale illisible ou de version incompatible ; elle est conservée.');
 return copy;
}
export function makeEditingCopy(project:Data,base:string,id:string,sequence:number):EditingCopy{
 // A blank numeric field is JSON null, retained for explicit correction after recovery.
 const values=JSON.parse(JSON.stringify(editingValues(project)));
 // configure() uses the material density as the authoritative input.
 if(Object.hasOwn(values.settings,'density_kg_m3')&&values.mechanical.material)values.settings.density_kg_m3=values.mechanical.material.density_kg_m3;
 return {schema_version:1,id,sequence,base_sha256:base,values,saved_utc:new Date().toISOString()};
}
export function editingStatus(copy:EditingCopy,project:Data,base:string){
 if(JSON.stringify(copy.values)===JSON.stringify(editingValues(project)))return 'applied';
 return copy.base_sha256===base?'recoverable':'conflict';
}
