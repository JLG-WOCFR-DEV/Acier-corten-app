import { execFileSync } from 'node:child_process';
import { dirname, resolve } from 'node:path';
import { existsSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { RequestContracts, ResponseContracts } from '../src/services/workerContracts.ts';

export function checkWorkerOperations(source, python) {
  const script = fileURLToPath(new URL('./worker-operation-inventory.py', import.meta.url));
  const inventory = JSON.parse(
    execFileSync(python, ['-I', script, source], { encoding: 'utf8', stdio: ['ignore', 'pipe', 'pipe'] }),
  );
  const requests = Object.keys(RequestContracts).sort(),
    responses = Object.keys(ResponseContracts).sort(),
    operations = inventory.operations;
  const missing_requests = operations.filter((name) => !requests.includes(name)),
    missing_responses = operations.filter((name) => !responses.includes(name));
  const obsolete_requests = requests.filter((name) => !operations.includes(name)),
    obsolete_responses = responses.filter((name) => !operations.includes(name));
  return {
    passed:
      !missing_requests.length && !missing_responses.length && !obsolete_requests.length && !obsolete_responses.length,
    source: inventory.source,
    operations,
    missing_requests,
    missing_responses,
    obsolete_requests,
    obsolete_responses,
    worker_executed: false,
  };
}
if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  try {
    const repo = resolve(dirname(fileURLToPath(import.meta.url)), '../..'),
      venv = resolve(repo, '.venv/bin/python');
    const result = checkWorkerOperations(
      process.argv[2] ?? resolve(repo, 'src/oxypanel/desktop_worker.py'),
      process.env.ACIER_CORTEN_BASE_PYTHON ?? (existsSync(venv) ? venv : 'python'),
    );
    if (!result.passed)
      process.stderr.write('Les opérations du worker et les contrats de requête/réponse doivent correspondre.\n');
    process.stdout.write(JSON.stringify(result) + '\n');
    process.exitCode = result.passed ? 0 : 1;
  } catch (error) {
    process.stderr.write(`Inventaire worker non vérifié : ${error.message}\n`);
    process.exitCode = 1;
  }
}
