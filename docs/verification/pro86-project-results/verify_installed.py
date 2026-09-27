"""Compare existing real results using the installed worker, without project writes.

Usage: python verify_installed.py INSTALLED_PYTHON PROJECT_A PROJECT_B OUTPUT
"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys


def main():
    python = Path(sys.argv[1]).absolute()
    paths = [str(Path(value).resolve()) for value in sys.argv[2:4]]
    output = Path(sys.argv[4]).resolve();output.mkdir(parents=True,exist_ok=False)
    operations = []
    def inventory():
        return {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for path in paths
                for p in Path(path).rglob('*') if p.is_file()}
    before = inventory()
    def request(operation,**payload):
        operations.append(operation)
        run = subprocess.run([str(python),'-I','-m','oxypanel.desktop_worker'],
                             input=json.dumps({'operation':operation,**payload})+'\n',
                             text=True,capture_output=True,cwd=output,timeout=120)
        if run.returncode:raise RuntimeError(run.stdout+run.stderr)
        return next(json.loads(line)['data'] for line in run.stdout.splitlines()
                    if json.loads(line).get('event')=='result')
    choices = request('project_result_choices',paths=paths)
    selections = [{'path':p['path'],'run_id':p['runs'][0]['id'],'signature':p['runs'][0]['signature']}
                  for p in choices['projects']]
    compared = request('compare_project_results',left=selections[0],right=selections[1])
    assert compared['compatible'] and len(compared['views'])==2
    assert all(value==0 for value in compared['delta_b_minus_a'].values())
    assert all(view['kind']=='result' and len(view['triangles'])>0 for view in compared['views'])
    assert inventory()==before
    summary = {'status':'passed','worker':str(python),'paths':paths,'operations':operations,
               'results':[{'id':row['id'],'signature':row['signature'],'current':row['current'],
                           'thickness_mm':row['thickness_mm'],'metrics':row['metrics']} for row in compared['results']],
               'views':len(compared['views']),'triangles':[len(view['triangles']) for view in compared['views']],
               'files_unchanged':len(before),'solver_runs_started':0,'native_ui_recipe':False}
    (output/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(summary,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
