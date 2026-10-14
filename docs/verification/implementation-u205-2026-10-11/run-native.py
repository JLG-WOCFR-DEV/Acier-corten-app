"""Own Tauri/WebKit UI, real worker and temporary project; no desktop input injection."""
from pathlib import Path
import json,os,re,shlex,socket,subprocess,tempfile,time,urllib.request
repo=Path(__file__).resolve().parents[3];proof=Path(__file__).resolve().parent
assert subprocess.run(['pgrep','-x','acier-corten-de'],capture_output=True).returncode==1, 'An existing native app must remain untouched'
with tempfile.TemporaryDirectory(prefix='acier-tools-inspector-') as temporary:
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
if request.get('operation') in ('preview_correction','analyze','check_generated_svg'):time.sleep(.7)
sys.stdin=io.StringIO(raw)
raise SystemExit(desktop_worker.main())
"""%(str(trace),str(responses)))
 launcher=base/'python-worker';launcher.write_text('#!/bin/sh\nexec '+shlex.quote(str(repo/'.venv/bin/python'))+' -I -u '+shlex.quote(str(worker))+' "$@"\n');launcher.chmod(0o755)
 with socket.socket() as probe:probe.bind(('127.0.0.1',0));port=probe.getsockname()[1]
 env={**os.environ,'GDK_BACKEND':'x11','GDK_SCALE':'1','NO_AT_BRIDGE':'0','ACIER_CORTEN_PYTHON':str(launcher),'XDG_DATA_HOME':str(base/'app-data'),'WEBKIT_INSPECTOR_HTTP_SERVER':f'127.0.0.1:{port}'}
 log=proof/'native.log'
 with log.open('w') as output:
  for mode in ['exercise','reopen']:
   app=subprocess.Popen(['bash',str(repo/'scripts/start-desktop.sh'),'--project',str(root)],cwd=repo,env=env,stdout=output,stderr=subprocess.STDOUT)
   try:
    for i in range(100):
     try:
      html=urllib.request.urlopen(f'http://127.0.0.1:{port}',timeout=1).read().decode()
      if 'tauri://' not in html:time.sleep(.1);continue
      path=re.search(r"/socket/[^']+",html).group(0)
      subprocess.run(['node',str(proof/'native-ui.cjs'),f'ws://127.0.0.1:{port}'+path,str(root),str(trace),str(responses),str(app.pid),mode],cwd=repo,check=True,timeout=90)
      break
     except (OSError,urllib.error.URLError):time.sleep(.1)
    else:raise RuntimeError('Owned native inspector not available')
   finally:
    if app.poll() is None:app.terminate()
    app.wait(timeout=10)
  receipt=json.loads(subprocess.check_output([str(repo/'.venv/bin/python'),'-c',"import json;from oxypanel.desktop_build import verify;print(json.dumps(verify('.', 'desktop/src-tauri/target/debug/acier-corten-desktop')))"],cwd=repo,text=True))
  (proof/'native-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n')
  checks=json.loads((proof/'native-checks.json').read_text());reopen=json.loads((proof/'native-reopen-checks.json').read_text())
  checks['checks'].extend(reopen['checks']);checks['passed']+=reopen['passed'];checks['binary_sha256']=receipt['binary_sha256'];checks['native_preference_recovered']=True
  (proof/'native-checks.json').write_text(json.dumps(checks,indent=2)+'\n');print(json.dumps(checks),flush=True)
