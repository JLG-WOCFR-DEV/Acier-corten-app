export type WorkshopRule={value:string;source:string;date:string;status:'provisional'|'confirmed';confirmed_by:string};
export type WorkshopProfile={schema_version:2;kind:'WorkshopProfile';revision:number;name:string;rules:Record<string,WorkshopRule>};
export type WorkshopState={profile:WorkshopProfile;etag:string;fields:Record<string,string>;confirmed_count:number;status:string;missing:string[]};
export const workshopDraftKey=(path:string)=>'oxypanel.workshop:'+JSON.stringify(path);
export function changeWorkshopRule(profile:WorkshopProfile,key:string,field:keyof WorkshopRule,value:string):WorkshopProfile{
 return {...profile,rules:{...profile.rules,[key]:{...profile.rules[key],[field]:value,
  ...(field==='status'?{}:{status:'provisional' as const})}}};
}
export function readWorkshopDraft(raw:string|null,fields:Record<string,string>):{base:string;profile:WorkshopProfile}|null{
 if(raw===null)return null;
 if(raw.length>70000)throw Error('Copie atelier trop volumineuse, conservée.');
 const value=JSON.parse(raw),p=value?.profile;
 if(typeof value?.base!=='string'||!/^[a-f0-9]{64}$/.test(value.base)||p?.schema_version!==2||p.kind!=='WorkshopProfile'||
  !Number.isSafeInteger(p.revision)||p.revision<0||typeof p.name!=='string'||p.name.length>120||!p.rules||
  Object.keys(p.rules).sort().join('|')!==Object.keys(fields).sort().join('|')||
  !Object.values(p.rules).every((r:any)=>r&&['value','source','date','confirmed_by'].every(k=>typeof r[k]==='string')&&['provisional','confirmed'].includes(r.status)))
  throw Error('Copie atelier illisible, conservée.');
 return value;
}
