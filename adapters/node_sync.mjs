import { spawnSync } from 'node:child_process';
const [budget, executable, ...argv] = process.argv.slice(2);
const r = spawnSync(executable, argv, {
  timeout: Number(budget) * 1000, encoding: 'utf8', maxBuffer: 65536,
});
console.log(JSON.stringify({
  outcome: r.error ? (r.error.code === 'ETIMEDOUT' ? 'timeout' : 'error') : 'completed',
  returncode: r.status, stdout: r.stdout ?? '', stderr: r.stderr ?? '',
}));
