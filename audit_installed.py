"""Verify an installed wheel outside the source checkout in a disposable venv."""
import argparse
import json
import os
import pathlib
import subprocess
import tempfile
import venv


class AuditEnv(venv.EnvBuilder):
    def post_setup(self, context):
        # Use venv's documented paths rather than assume a POSIX bin directory.
        self.python = context.env_exec_cmd
        self.scripts = pathlib.Path(context.bin_path)


def require(condition, detail):
    if not condition:
        raise RuntimeError(detail)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('wheel', type=pathlib.Path)
    parser.add_argument('--smoke-only', action='store_true',
                        help='check installation and clean/nonzero cases only')
    args = parser.parse_args()
    wheel = args.wheel.resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ten-pg-install-') as root:
        root = pathlib.Path(root)
        env = root / 'venv'
        builder = AuditEnv(with_pip=True)
        builder.create(env)
        python = builder.python
        cli = str(builder.scripts / ('ten-process-guard.exe' if os.name == 'nt'
                                     else 'ten-process-guard'))
        # Check the installed environment, not imports inherited from the caller.
        # This is ordinary environment hygiene, not isolation from hostile code.
        run_env = {key: value for key, value in os.environ.items()
                   if key.upper() not in {'PYTHONPATH', 'PYTHONHOME', 'PYTHONUSERBASE'}}
        def run(argv, expected=0):
            proc = subprocess.run(argv, cwd=root, capture_output=True, text=True,
                                  timeout=90, env=run_env)
            if proc.returncode != expected:
                raise RuntimeError(f'{argv}: {proc.returncode}, expected {expected}; {proc.stderr}; {proc.stdout}')
            return proc.stdout
        run([python, '-m', 'pip', 'install', '--no-index', '--no-deps', str(wheel)])
        meta = json.loads(run([python, '-c', "import importlib.metadata as m, importlib.util as u, json; d=m.distribution('ten-process-guard'); print(json.dumps({'version':d.version,'requires':d.requires or [],'license':d.metadata['License-Expression'],'fixture':u.find_spec('ten_process_guard.fixture') is not None,'top_level_probe':u.find_spec('probe') is not None,'top_level_fixture':u.find_spec('fixture') is not None}))"]))
        require(meta == {'version':'0.1.0.dev2','requires':[],'license':'MIT',
                         'fixture':True,'top_level_probe':False,'top_level_fixture':False}, meta)
        require('--scenario' in run([cli, '--help']), 'installed CLI help missing --scenario')
        cmd = [python, '-m', 'ten_process_guard.python_adapter']
        module = json.loads(run([python, '-m', 'ten_process_guard', '--scenario', 'clean', '--', *cmd]))
        require([c['scenario'] for c in module['cases']] == ['clean'] and
                all(c['classification'] == 'within_contract' for c in module['cases']), module)
        scenarios = ['clean', 'nonzero'] if args.smoke_only else [
            'clean', 'nonzero', 'slow', 'stdout', 'stderr', 'both']
        selections = [arg for case in scenarios for arg in ('--scenario', case)]
        matrix = json.loads(run([cli, *selections, '--', *cmd]))
        require([c['scenario'] for c in matrix['cases']] == scenarios and
                all(c['classification'] == 'within_contract' for c in matrix['cases']), matrix)
        failure = json.loads(run([cli, '--scenario', 'clean', '--', str(root / 'missing-adapter')], expected=1))
        require([c['scenario'] for c in failure['cases']] == ['clean'] and
                all(c['classification'] == 'launch_error' for c in failure['cases']), failure)
        print(json.dumps({'mode': 'smoke' if args.smoke_only else 'full',
                          'metadata':meta,'help':True,'module':module,'matrix':matrix,
                          'failure':failure}, indent=2))

if __name__ == '__main__':
    main()
