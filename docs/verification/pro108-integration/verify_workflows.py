"""Structural/shell checks only; does not emulate GitHub Actions or run jobs."""
import json
from pathlib import Path
import subprocess
import yaml

ROOT=Path(__file__).resolve().parents[3]
BASE='96007ae506448641cfcf18e70a8eeafdf7cdc95f'
old=yaml.load(subprocess.check_output(['git','show',BASE+':.github/workflows/ci.yml'],cwd=ROOT,text=True),Loader=yaml.BaseLoader)
ci=yaml.load((ROOT/'.github/workflows/ci.yml').read_text(),Loader=yaml.BaseLoader)
containers=yaml.load((ROOT/'.github/workflows/containers.yml').read_text(),Loader=yaml.BaseLoader)
assert set(ci['on'])=={'push','pull_request','workflow_dispatch'}
assert containers['on']=='workflow_dispatch'
assert ci['permissions']==containers['permissions']=={'contents':'read'}
assert ci['jobs']['pipeline']['strategy']['matrix']==containers['jobs']['containers']['strategy']['matrix']==old['jobs']['pipeline']['strategy']['matrix']
assert ci['jobs']['pipeline']['timeout-minutes']==containers['jobs']['containers']['timeout-minutes']=='15'
old_steps={s.get('name'):s for s in old['jobs']['pipeline']['steps'] if 'name' in s}
new_steps={s.get('name'):s for s in containers['jobs']['containers']['steps'] if 'name' in s}
assert new_steps['CalculiX convergence experiment']==old_steps['CalculiX convergence experiment']
expected=old_steps['Docker tests and demo']['run'].replace('python -m pytest -q\n',"python -m pytest -q -m 'not docker and not campaign'\n")
assert new_steps['Docker tests and demo']['run']==expected
assert ci['jobs']['desktop-web']==old['jobs']['desktop-web']
for job in ci['jobs'].values():
    for step in job['steps']:
        command=step.get('run','')
        assert not any(line.strip().startswith('docker ') for line in command.splitlines())
        assert 'run_solvers.py' not in command and 'run_mechanical_campaign' not in command
assert "-m 'not docker and not campaign'" in next(s for s in ci['jobs']['pipeline']['steps'] if s.get('name')=='Tests and demo')['run']
checks=[]
for filename in (ROOT/'.github/workflows').glob('*.yml'):
    document=yaml.load(filename.read_text(),Loader=yaml.BaseLoader)
    for name,job in document['jobs'].items():
        for index,step in enumerate(job['steps']):
            if 'run' in step:
                result=subprocess.run(['bash','-n'],input=step['run'],capture_output=True,text=True)
                assert result.returncode==0,(str(filename),name,index,result.stderr)
                checks.append({'workflow':filename.name,'job':name,'step':index+1})
evidence={'base_commit':BASE,'yaml_parser':'PyYAML '+yaml.__version__,'run_blocks_syntax_checked':checks,
          'automatic_ci_has_no_direct_docker_or_solver_command':True,'manual_jobs_preserved':True,'matrix_preserved':True,
          'remote_execution_verified':False,
          'validation_note':'An initial substring check matched docker in the pytest exclusion expression; corrected to inspect command starts. No workflow job was run by these checks.'}
(Path(__file__).parent/'workflows.json').write_text(json.dumps(evidence,indent=2)+'\n')
print(f'{len(checks)} shell blocks checked; workflow structure and moved steps verified.')
