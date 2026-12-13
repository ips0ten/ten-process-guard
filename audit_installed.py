"""Verify an installed wheel outside the source checkout in a disposable venv."""
import json
import pathlib
import subprocess
import sys
import tempfile
import venv


def main():
    wheel = pathlib.Path(sys.argv[1]).resolve(strict=True)
    with tempfile.TemporaryDirectory(prefix='ten-pg-install-') as root:
        root = pathlib.Path(root)
        env = root / 'venv'
        venv.EnvBuilder(with_pip=True).create(env)
        python = str(env / 'bin/python')
        cli = str(env / 'bin/ten-process-guard')
        def run(argv, expected=0):
            proc = subprocess.run(argv, cwd=root, capture_output=True, text=True, timeout=90)
            if proc.returncode != expected:
                raise RuntimeError(f'{argv}: {proc.returncode}, expected {expected}; {proc.stderr}; {proc.stdout}')
            return proc.stdout
        run([python, '-m', 'pip', 'install', '--no-index', '--no-deps', str(wheel)])
        meta = json.loads(run([python, '-c', "import importlib.metadata as m, importlib.util as u, json; d=m.distribution('ten-process-guard'); print(json.dumps({'version':d.version,'requires':d.requires or [],'license':d.metadata['License-Expression'],'fixture':u.find_spec('ten_process_guard.fixture') is not None,'top_level_probe':u.find_spec('probe') is not None,'top_level_fixture':u.find_spec('fixture') is not None}))"]))
        assert meta == {'version':'0.1.0.dev2','requires':[],'license':'MIT','fixture':True,'top_level_probe':False,'top_level_fixture':False}, meta
        assert '--scenario' in run([cli, '--help'])
        cmd = [python, '-m', 'ten_process_guard.python_adapter']
        module = json.loads(run([python, '-m', 'ten_process_guard', '--scenario', 'clean', '--', *cmd]))
        assert module['cases'][0]['classification'] == 'within_contract', module
        matrix = json.loads(run([cli, '--', *cmd]))
        assert len(matrix['cases']) == 6 and all(c['classification']=='within_contract' for c in matrix['cases']), matrix
        failure = json.loads(run([cli, '--scenario', 'clean', '--', str(root / 'missing-adapter')], expected=1))
        assert failure['cases'][0]['classification'] == 'launch_error', failure
        print(json.dumps({'metadata':meta,'help':True,'module':module,'matrix':matrix,'failure':failure}, indent=2))

if __name__ == '__main__':
    main()
