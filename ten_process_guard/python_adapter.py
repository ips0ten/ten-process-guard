import json
import subprocess
import sys


def text(value):
    return (value or b'').decode('utf-8', 'replace')



def main():
    try:
        r = subprocess.run(sys.argv[2:], capture_output=True, timeout=float(sys.argv[1]))
        report = dict(outcome='completed', returncode=r.returncode,
                      stdout=text(r.stdout), stderr=text(r.stderr))
    except subprocess.TimeoutExpired as e:
        report = dict(outcome='timeout', returncode=None,
                      stdout=text(e.stdout), stderr=text(e.stderr))
    sys.stdout.buffer.write((json.dumps(report) + '\n').encode('utf-8'))


if __name__ == "__main__":
    main()
