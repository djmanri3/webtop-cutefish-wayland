"""Read compositor frame-rate measurements from its existing session D-Bus API.
Run inside the container as abc: python3 - < tests/render-stats.py
"""
import os
from pathlib import Path
import subprocess
import time

pids = subprocess.check_output([
    'pgrep', '-u', str(os.getuid()), '-f', '^/usr/bin/cutefish-compositor '
], text=True).split()
if len(pids) != 1:
    raise RuntimeError('Expected one running Cutefish compositor')
entries = Path('/proc', pids[0], 'environ').read_bytes().split(b'\0')
variables = dict(entry.split(b'=', 1) for entry in entries if b'=' in entry)
environment = os.environ.copy()
environment['DBUS_SESSION_BUS_ADDRESS'] = variables[b'DBUS_SESSION_BUS_ADDRESS'].decode()
for sample in range(5):
    output = subprocess.check_output([
        'gdbus', 'call', '--session', '--dest', 'org.cutefish.WindowDebug1',
        '--object-path', '/org/cutefish/WindowDebug1',
        '--method', 'org.cutefish.WindowDebug1.OutputStats'
    ], env=environment, text=True).strip()
    print(output, flush=True)
    if sample < 4:
        time.sleep(1.1)
