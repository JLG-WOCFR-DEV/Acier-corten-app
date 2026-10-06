import {test} from 'node:test';
import assert from 'node:assert/strict';
import {parseError,errorMessage,operationIssue,capabilityIssue,runIssue} from '../src/actionableError.ts';

test('worker envelope and legacy failures retain original cause without executing its content',()=>{
 const envelope={kind:'worker_error',message:'<script>bad()</script>',code:'future_schema',operation:'open_project'};
 assert.equal(parseError(JSON.stringify(envelope)).code,'future_schema');
 assert.equal(errorMessage(envelope),envelope.message);
 assert.equal(errorMessage(new Error('ancien message')),'ancien message');
 assert.equal(errorMessage('{invalid'),'{invalid');
 assert.equal(errorMessage('null'),'null');
 assert.equal(operationIssue(JSON.stringify(envelope)).title,'Version du projet plus récente');
});
test('import failures and explicit recovery retain distinct guidance',()=>{
 const envelope=(operation,code,message)=>JSON.stringify({kind:'worker_error',operation,code,message});
 assert.equal(operationIssue(envelope('analyze',null,'Chemin SVG ouvert')).title,'Analyse interrompue');
 assert.equal(operationIssue(envelope('analyze',null,"Rapport largeur/hauteur différent : recadrer explicitement l'image, sans déformation automatique.")).title,'Proportions refusées');
 assert.match(operationIssue(envelope('analyze',null,'Rapport largeur/hauteur différent')).next,/Largeur et Hauteur/);
 assert.match(operationIssue(envelope('analyze',null,'Chemin SVG ouvert')).detail,/Chemin SVG ouvert/);
 assert.equal(operationIssue(envelope('new_project','file_missing','source.png')).title,'Fichier introuvable');
 assert.equal(operationIssue(envelope('export_review','permission_denied','dossier')).title,'Accès au fichier refusé');
 assert.match(operationIssue('Reprise explicite : recover_project.').title,/Récupération/);
 assert.match(operationIssue(envelope('open_project','schema','Projet refusé')).title,/interrompue/);
});
test('availability failures remain distinct and do not request automatic solver substitution',()=>{
 assert.equal(capabilityIssue('available','ok'),null);
 for(const reason of ['docker_unavailable','image_missing','native_linux_x86_required']){
  const issue=capabilityIssue(reason,'cause conservée');
  assert.equal(issue.detail,'cause conservée');assert.ok(issue.next);
 }
 assert.notEqual(capabilityIssue('docker_unavailable','').title,capabilityIssue('image_missing','').title);
});
test('run diagnostics prioritize integrity and the verified execution state',()=>{
 assert.equal(runIssue({execution_status:'completed'}),null);
 assert.match(runIssue({execution_status:'completed',read_error:'Empreinte incorrecte'}).title,/refusée/);
 const issue=runIssue({execution_status:'completed',data:{execution_status:'timed_out',reason:'Délai de 360 s'}});
 assert.equal(issue.title,'Délai de calcul dépassé');assert.equal(issue.detail,'Délai de 360 s');
 assert.equal(runIssue({execution_status:'failed'}).title,'Calcul échoué');
 assert.equal(runIssue({execution_status:'cancelled'}).title,'Calcul annulé');
 assert.equal(runIssue(null),null);
});
test('structured mechanical failures keep causes distinct and never override integrity or success',()=>{
 const titles={mesh_resource_limit:'Maillage trop volumineux',mesh_quality_refused:'Qualité du maillage insuffisante',solver_feature_unavailable:'Méthode indisponible dans le solveur',solver_precision_refused:'Précision du solveur insuffisante'};
 for(const [code,title] of Object.entries(titles)){
  const data={execution_status:'failed',failure_diagnostic:{schema_version:1,code,message:'Cause mesurée',action:'Examinez le cas'}};
  assert.equal(runIssue({data}).title,title);
  assert.equal(runIssue({data}).detail,'Cause mesurée');
  assert.match(runIssue({data}).next,/rapport détaillé/);
  assert.equal(runIssue({data:{...data,execution_status:'completed'}}),null);
  assert.match(runIssue({data,read_error:'corrompu'}).title,/refusée/);
 }
 assert.equal(runIssue({execution_status:'failed',failure_diagnostic:{schema_version:1,code:'constructor'}}).title,'Calcul échoué');
});


test('internal and transport errors guide verification without claiming rollback',()=>{
 for(const code of ['internal','worker_terminated','worker_io','worker_protocol']){
  const issue=operationIssue(JSON.stringify({kind:'worker_error',code,operation:'analyze',message:'Opération interrompue'}));
  assert.match(issue.next,/Rouvrez le projet/);
  assert.doesNotMatch(issue.consequence,/nouvelle géométrie contrôlée|restauré|annulé/);
  assert.equal(issue.detail,'Opération interrompue');
 }
});
