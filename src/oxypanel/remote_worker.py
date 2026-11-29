"""SSH-only entry point installed with the worker on the chosen Linux machine."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
from .doctor import diagnose
from .mechanical_case import MechanicalCase,read_geometry,read_json,write_json
from .mechanical import physical_digest
from .mechanical_study import verified_json
from .transport import extract,archive
from .model import InputError


def job_folder(identifier):
    if not re.fullmatch(r'[a-f0-9]{32}',identifier or ''):
        raise InputError('Identifiant distant invalide')
    root=Path(os.environ.get('ACIER_CORTEN_JOB_ROOT',str(Path.home()/'.local/share/acier-corten/jobs'))).resolve()
    return root/identifier


def start(identifier,solver,data):
    folder=job_folder(identifier)
    if folder.exists():
        raise InputError('Identifiant déjà présent : consulter son statut, ne pas soumettre à nouveau')
    folder.mkdir(parents=True)
    packet=folder/'packet'
    packet.mkdir()
    extract(data,packet,64*1024**2)
    verified_json(packet,'case.json')
    case,source=MechanicalCase.load(packet/'case.json')
    if source.parent!=packet.resolve():
        raise InputError('La source doit être contenue dans le paquet')
    fingerprint=physical_digest(case,read_geometry(case,source))
    state={'schema_version':1,'id':identifier,'physical_sha256':fingerprint,'execution_status':'running'}
    write_json(folder/'job.json',state)
    with (folder/'process.log').open('wb') as log:
        process=subprocess.Popen([sys.executable,'-m','oxypanel.cli','mechanical-study','--case',str(packet/'case.json'),
                                  '--solver',solver,'--out',str(folder/'result')],stdin=subprocess.DEVNULL,stdout=log,stderr=log,start_new_session=True)
    state['pid']=process.pid
    write_json(folder/'job.json',state)
    return state


def status(identifier):
    folder=job_folder(identifier)
    state=read_json(folder/'job.json')
    if (folder/'result/study.json').exists():
        study=read_json(folder/'result/study.json')
        state['execution_status']=study['execution_status']
        state['numerical_status']=study['numerical_status']
        if state['execution_status']!='running' and not (folder/'result/manifest.json').is_file():
            state.update(execution_status='running',stage='finalizing_evidence')
    if state['execution_status']=='running':
        try:
            os.kill(state['pid'],0)
        except ProcessLookupError:
            state.update(execution_status='failed',reason='Processus distant interrompu, résultat incomplet')
    state['result_ready']=(folder/'result/manifest.json').is_file()
    return state


def main():
    p=argparse.ArgumentParser()
    p.add_argument('action',choices=('doctor','start','status','fetch'))
    p.add_argument('--id')
    p.add_argument('--solver',choices=('aster','calculix'),default='aster')
    args=p.parse_args()
    try:
        if args.action=='doctor':
            result=diagnose()
        elif args.action=='start':
            result=start(args.id,args.solver,sys.stdin.buffer.read(64*1024**2+1))
        elif args.action=='status':
            result=status(args.id)
        else:
            state=status(args.id)
            if state['execution_status'] not in ('completed','failed','cancelled','timed_out'):
                raise InputError('Calcul distant encore actif')
            folder=job_folder(args.id)/'result'
            verified_json(folder,'study.json')
            sys.stdout.buffer.write(archive(folder))
            return 0
        print(json.dumps(result,ensure_ascii=False))
        return 0
    except (OSError,ValueError,KeyError,tarfile.TarError) as exc:
        print(str(exc),file=sys.stderr)
        return 2


if __name__=='__main__':
    raise SystemExit(main())
