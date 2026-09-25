type Probe={available?:unknown;reason?:unknown;detail?:unknown;image?:unknown};
export type MachineDiagnostic={host?:{system?:string;architecture?:string};gmsh?:Probe;docker?:Probe;solvers?:Record<string,Probe>};
export type CapabilityRow={id:string;name:string;state:'available'|'unavailable'|'unknown';label:string;reason?:unknown;detail:string};
export function capabilityRows(diagnostic:MachineDiagnostic|null):CapabilityRow[]{
 const probes:[string,string,Probe|undefined][]=[['gmsh','Gmsh',diagnostic?.gmsh],['docker','Docker',diagnostic?.docker],
  ['aster','Code_Aster',diagnostic?.solvers?.aster],['calculix','CalculiX',diagnostic?.solvers?.calculix]];
 return probes.map(([id,name,probe])=>{
  const state=probe?.available===true?'available':probe?.available===false?'unavailable':'unknown';
  let label=state==='available'?'Disponible localement':state==='unknown'?'Non vérifié':'Indisponible';
  if(state==='unavailable'){
   if(probe?.reason==='native_linux_x86_required')label='Linux x86 nécessaire';
   else if(probe?.reason==='image_missing')label='Image du solveur indisponible';
   else if(probe?.reason==='docker_unavailable')label='Docker inaccessible';
  }
  return {id,name,state,label,reason:state==='unavailable'?probe?.reason:undefined,
   detail:[typeof probe?.detail==='string'?probe.detail:'',typeof probe?.image==='string'?`Image : ${probe.image}`:''].filter(Boolean).join('\n')};
 });
}
