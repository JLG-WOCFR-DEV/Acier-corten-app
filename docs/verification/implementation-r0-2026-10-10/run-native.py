from pathlib import Path
from importlib.machinery import SourceFileLoader
import json,time,subprocess
m=SourceFileLoader('r0_atspi','docs/verification/implementation-r0-2026-10-10/atspi.py').load_module()
root=Path('/tmp/acier-r0-native/project');checks=[]
def wait(read):
 for _ in range(100):
  try:
   value=read()
   if value:return value
  except (StopIteration,RuntimeError):pass
  time.sleep(.1)
 raise RuntimeError('native condition timeout')
def count():return len(list((root/'proposals').glob('*/proposal.json')))
def press(key):
 subprocess.run(['xdotool','windowfocus','--sync','14680067'],check=True)
 subprocess.run(['xdotool','key',{65293:'Return',65363:'Right',65307:'Escape'}[key]],check=True)
def check(name,ok):
 assert ok,name
 checks.append(name)
def revision():return json.loads((root/'project.json').read_text())['active_revision']
def file_params():
 f=max((root/'proposals').glob('*/proposal.json'),key=lambda p:p.stat().st_mtime_ns)
 return json.loads(f.read_text())['parameters']
m.click('Préparer un pont pour cet îlot')
wait(lambda: m.find('Appliquer et réanalyser').get_state_set().contains(m.Atspi.StateType.ENABLED))
time.sleep(.2)
first=file_params();second=None
check('native bridge proposal exists',first['width_mm']==8 and 'start' in first)
def geometry():
 project=json.loads((root/'project.json').read_text())
 entry=next(item for item in project['revisions'] if item['id']==project['active_revision'])
 return (root/entry['directory']/'panel-01.wkt').read_text()
def wait_idle():
 wait(lambda: m.find('Analyser la géométrie →').get_state_set().contains(m.Atspi.StateType.ENABLED))
old=revision();before_geometry=geometry();m.click('Appliquer et réanalyser');new=wait(lambda:revision()!=old and revision());wait_idle();applied_geometry=geometry()
check('native apply creates new revision and geometry',new!=old and applied_geometry!=before_geometry)
m.click('Annuler');undone=wait(lambda:revision()!=new and revision());wait_idle();undone_geometry=geometry()
check('native undo restores original geometry in a new revision',undone_geometry==before_geometry and undone!=old)
m.click('Rétablir');redone=wait(lambda:revision()!=undone and revision());wait_idle();redone_geometry=geometry()
check('native redo restores corrected geometry in a new revision',redone_geometry==applied_geometry and redone!=new)
for name,content in [('before',before_geometry),('applied',applied_geometry),('undone',undone_geometry),('redone',redone_geometry)]:
 Path('docs/verification/implementation-r0-2026-10-10/native-'+name+'.wkt').write_text(content)
receipt=json.loads(subprocess.check_output(['.venv/bin/python','-c', "import json; from oxypanel.desktop_build import verify; print(json.dumps(verify('.', 'desktop/src-tauri/target/debug/acier-corten-desktop')))"]))
result={'passed':len(checks),'checks':checks,'first_parameters':first,'second_parameters':second,'revision_before':old,'revision_after':new,'revision_undo':undone,'revision_redo':redone,'native':True,'platform':'Linux x86_64, XWayland, GDK_SCALE=1, WEBKIT_DISABLE_DMABUF_RENDERER=1','binary_sha256':receipt['binary_sha256'],'source_project':str(root),'solvers_run':False,'keyboard_native_verified':False,'keyboard_limitation':'AT-SPI focus succeeds but synthesized keys are not consistently delivered; keyboard sequence proved in real React StrictMode browser fixture' }
Path('docs/verification/implementation-r0-2026-10-10/native-checks.json').write_text(json.dumps(result,indent=2)+'\n');print(json.dumps(result))
