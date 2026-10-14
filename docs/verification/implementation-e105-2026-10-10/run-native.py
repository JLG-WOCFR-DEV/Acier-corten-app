"""Native preview recipe, isolated project and real worker with a small read delay."""
from pathlib import Path
from importlib.machinery import SourceFileLoader
import json, os, shlex, subprocess, tempfile, time
repo=Path(__file__).resolve().parents[3];proof=Path(__file__).resolve().parent
m=SourceFileLoader('atspi',str(repo/'docs/verification/implementation-r0-2026-10-10/atspi.py')).load_module()
assert not any(m.Atspi.get_desktop(0).get_child_at_index(i).get_name()=='acier-corten-desktop' for i in range(m.Atspi.get_desktop(0).get_child_count())), 'An existing native app must be left untouched'
checks=[]
def wait(read,seconds=15):
 end=time.monotonic()+seconds
 while time.monotonic()<end:
  try:
   value=read()
   if value:return value
  except (StopIteration,RuntimeError,json.JSONDecodeError):pass
  time.sleep(.05)
 raise RuntimeError('Native condition timed out')
def check(name,value):
 assert value,name
 checks.append(name)
def read_lines(path):
 if not path.exists():return []
 return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
with tempfile.TemporaryDirectory(prefix='acier-e105-native-') as temporary:
 base=Path(temporary);root=base/'project';trace=base/'requests.jsonl';responses=base/'responses.jsonl'
 setup="""from pathlib import Path
from oxypanel import projects
import sys
base=Path(sys.argv[1]);source=base/'native-preview.svg'
source.write_text('<svg xmlns="http://www.w3.org/2000/svg" width="200mm" height="300mm" viewBox="0 0 200 300"><path fill-rule="evenodd" d="M0 0H200V300H0Z M20 20H180V280H20Z M70 100H130V200H70Z"/></svg>')
projects.new_project(base/'project',source,{'panel_width_mm':200,'panel_height_mm':300});projects.analyze_project(base/'project')
"""
 subprocess.run([str(repo/'.venv/bin/python'),'-I','-c',setup,str(base)],check=True)
 worker=base/'worker.py'
 worker.write_text("""import io,json,sys,time
from pathlib import Path
from oxypanel import desktop_worker
raw=sys.stdin.readline(2*1024*1024);request=json.loads(raw)
with Path(%r).open('a') as trace:trace.write(json.dumps(request)+'\\n')
stdout=sys.stdout
class Tee:
 def write(self,value):
  with Path(%r).open('a') as trace:trace.write(value)
  return stdout.write(value)
 def flush(self):stdout.flush()
sys.stdout=Tee()
if request.get('operation')=='preview_correction':time.sleep(.7)
sys.stdin=io.StringIO(raw)
raise SystemExit(desktop_worker.main())
"""%(str(trace),str(responses)))
 launcher=base/'python-worker';launcher.write_text('#!/bin/sh\nexec '+shlex.quote(str(repo/'.venv/bin/python'))+' -I -u '+shlex.quote(str(worker))+' "$@"\n');launcher.chmod(0o755)
 env={**os.environ,'GDK_BACKEND':'x11','GDK_SCALE':'1','NO_AT_BRIDGE':'0','ACIER_CORTEN_PYTHON':str(launcher),'XDG_DATA_HOME':str(base/'app-data')}
 log=proof/'native.log'
 with log.open('w') as output:
  app=subprocess.Popen(['bash',str(repo/'scripts/start-desktop.sh'),'--project',str(root)],cwd=repo,env=env,stdout=output,stderr=subprocess.STDOUT)
  held=False
  try:
   wait(lambda:m.app().get_process_id()==app.pid)
   wait(lambda:m.find('Largeur / panneau 200 mm'))
   wait(lambda:'Worker open_project: completed' in log.read_text())
   check('native initial project opens and real worker fields remain usable through Effect services',all(m.find(name) for name in ['Largeur / panneau 200 mm','Hauteur 300 mm','Épaisseur 3 mm']))
   m.click('Géométrie');m.click('Dessin 2D')
   if not any(n.get_name()=='Départ du pont' for n in m.nodes()):m.click('Corrections réversibles')
   wait(lambda:m.find('Départ du pont'))
   check('native overlay exposes four accessible icon actions',all(m.find(name) for name in ['Agrandir','Réduire','Déplacer à droite','Recentrer']))
   wait(lambda:not any(n.get_name()=='Annuler' and n.get_state_set().contains(m.Atspi.StateType.ENABLED) for n in m.nodes()))
   before=json.loads((root/'project.json').read_text())['active_revision']
   group=m.find('Poignées de correction').get_component_iface().get_extents(m.Atspi.CoordType.SCREEN)
   window_id=subprocess.check_output(['xdotool','search','--onlyvisible','--pid',str(app.pid)],text=True).strip().splitlines()[0]
   def move(x,y):subprocess.run(['xdotool','mousemove','--sync',str(round(x)),str(round(y))],check=True)
   y=group.y+group.height*.5
   move(group.x+group.width*.55,y);subprocess.run(['xdotool','mousedown','1'],check=True);held=True
   move(group.x+group.width*.25,y)
   previews=lambda:[r for r in read_lines(trace) if r['operation']=='preview_correction']
   wait(lambda:len(previews())==1)
   for fraction in [.2,.12,.05]:move(group.x+group.width*fraction,y);time.sleep(.04)
   wait(lambda:len(previews())==2)
   check('successive native gestures coalesce while the first read runs',len(previews())==2)
   wait(lambda:log.read_text().count('Worker preview_correction: completed')==2)
   check('latest native preview uses the final gesture',abs(previews()[-1]['parameters']['end'][0]-10)<1.5)
   check('Python payloads contain no Tauri request metadata',all('request_id' not in r and 'protocol_version' not in r for r in read_lines(trace)))
   frames=read_lines(responses)
   preview_results=[frame['data'] for frame in frames if frame.get('event')=='result' and isinstance(frame.get('data'),dict) and frame['data'].get('purpose')=='transient_preview_not_a_revision']
   check('real previews remain transient and use the expected revision',len(preview_results)==2 and all(r['persisted'] is False and r['base_revision']==before for r in preview_results))
   check('native preview does not alter the active revision',json.loads((root/'project.json').read_text())['active_revision']==before)
   window_geometry=dict(line.split('=',1) for line in subprocess.check_output(['xdotool','getwindowgeometry','--shell',window_id],text=True).splitlines() if '=' in line)
   pixel_probe={}
   def painted():
    subprocess.run(['import','-window',window_id,str(proof/'native-preview.png')],check=True)
    coordinates=[round(group.x+group.width*.2-int(window_geometry['X'])),round(group.y+group.height*(.5+2/300)-int(window_geometry['Y'])),round(group.x+group.width*.05-int(window_geometry['X'])),round(group.y+group.height*.6-int(window_geometry['Y']))]
    result=json.loads(subprocess.check_output([str(repo/'.venv/bin/python'),'-c',"import json,sys;from PIL import Image;im=Image.open(sys.argv[1]);a=list(map(int,sys.argv[2:]));b=im.getpixel(tuple(a[:2]));f=im.getpixel(tuple(a[2:]));print(json.dumps({'bridge':b,'frame':f,'painted':max(b[:3])-min(b[:3])>20 and all(abs(x-y)<4 for x,y in zip(b,f))}))",str(proof/'native-preview.png'),*map(str,coordinates)],text=True))
    pixel_probe.update(result);return result['painted']
   wait(painted,seconds=6)
   check('latest transient bridge is actually painted in the native view',pixel_probe['painted'])
   after=preview_results[-1]['after']
   assert not any(f['code']=='DISCONNECTED_METAL' for f in after['findings'])
   wait(lambda:not any('DISCONNECTED_METAL' in n.get_name() for n in m.nodes()))
   check('native observations use the corrected preview report rather than the stored disconnected geometry',not any('DISCONNECTED_METAL' in n.get_name() for n in m.nodes()))
   move(group.x-15,y);subprocess.run(['xdotool','mouseup','1'],check=True);held=False;time.sleep(.25)
   check('releasing outside the panel does not create a proposal or revision',not any(r['operation']=='propose_correction' for r in read_lines(trace)) and json.loads((root/'project.json').read_text())['active_revision']==before)
   wait(lambda:any('DISCONNECTED_METAL' in n.get_name() for n in m.nodes()))
   check('dropping the gesture restores the stored geometry observations',any('DISCONNECTED_METAL' in n.get_name() for n in m.nodes()))
   receipt=json.loads(subprocess.check_output([str(repo/'.venv/bin/python'),'-c',"import json;from oxypanel.desktop_build import verify;print(json.dumps(verify('.', 'desktop/src-tauri/target/debug/acier-corten-desktop')))"],cwd=repo,text=True))
   (proof/'native-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
   result={'native':True,'checks':checks,'passed':len(checks),'binary_sha256':receipt['binary_sha256'],'ui_process_id':app.pid,'window_id':window_id,'revision':before,'preview_parameters':[r['parameters'] for r in previews()], 'pixel_probe':pixel_probe, 'preview_geometry_status':after['geometry_status'], 'preview_metrics':after['metrics'], 'preview_finding_codes':[f['code'] for f in after['findings']], 'solvers_run':False,'scope':'real Tauri, Effect, scheduler and Python previews; 0.7s delay on transient reads only; isolated project and app-data directory','platform':'Linux x86_64 / XWayland, GDK_BACKEND=x11, GDK_SCALE=1'}
   (proof/'native-checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
  except BaseException:
   (proof/'native-ui-diagnostic.txt').write_text('\n'.join(n.get_role_name()+' '+n.get_name() for n in m.nodes()))
   raise
  finally:
   if held:subprocess.run(['xdotool','mouseup','1'],check=True)
   if app.poll() is None:app.terminate()
   app.wait(timeout=10)
