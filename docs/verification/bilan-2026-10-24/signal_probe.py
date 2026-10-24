import json
import os
import sys

PREFIX = '/tmp/acier-bilan-20261024-signals'

def record(data):
    try:
        with open(f'{PREFIX}-{os.getpid()}.jsonl', 'a') as stream:
            stream.write(json.dumps(data) + '\n')
    except OSError:
        pass

def pytest_configure(config):
    record({'event': 'configure', 'pid': os.getpid(), 'worker': os.environ.get('PYTEST_XDIST_WORKER')})
    def audit(event, args):
        if event == 'os.kill':
            record({'event': event, 'actor': os.getpid(), 'target': args[0], 'signal': int(args[1])})
    sys.addaudithook(audit)

def pytest_testnodedown(node, error):
    process = getattr(getattr(node.gateway, '_io', None), 'popen', None)
    if process is not None:
        process.poll()
    record({'event': 'node_down', 'node': node.gateway.id, 'error': str(error), 'pid': getattr(process, 'pid', None), 'returncode': getattr(process, 'returncode', None)})
