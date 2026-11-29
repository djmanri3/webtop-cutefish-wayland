#!/usr/bin/python3
# SPDX-License-Identifier: BSD-3-Clause
"""Geometry/colour Chromium native messaging bridge; no network listener or CDP."""
import json
import os
from pathlib import Path
import struct
import subprocess
import sys

ORIGIN = 'chrome-extension://fhhplccihmngcanbokciiolfcpkdicnl/'
MAX_MESSAGE = 1024 * 1024

def read_exact(stream, size):
    data = bytearray()
    while len(data) < size:
        part = stream.read(size-len(data))
        if not part:
            return None
        data.extend(part)
    return bytes(data)

def session_environment():
    environment = os.environ.copy()
    if environment.get('DBUS_SESSION_BUS_ADDRESS'):
        return environment
    # Desktop launches inherit the bus. Also support the existing container's
    # command-line launch workflow without starting a separate session bus.
    matches = []
    for directory in Path('/proc').iterdir():
        if not directory.name.isdigit():
            continue
        try:
            if directory.stat().st_uid != os.getuid():
                continue
            if Path(directory, 'exe').resolve() != Path('/usr/bin/cutefish-compositor'):
                continue
            variables = dict(v.split(b'=', 1) for v in Path(directory, 'environ').read_bytes().split(b'\0') if b'=' in v)
            bus = variables.get(b'DBUS_SESSION_BUS_ADDRESS')
            if bus:
                matches.append(bus.decode())
        except (OSError, ValueError):
            continue
    if len(matches) != 1:
        raise RuntimeError('No unique Cutefish session')
    environment['DBUS_SESSION_BUS_ADDRESS'] = matches[0]
    return environment

def invoke(message, environment):
    op = message.get('op')
    if op == 'regions':
        method, value = 'UpdateBrowserRegions', json.dumps(message, separators=(',', ':'))
    elif op == 'clear':
        method, value = 'ClearBrowserRegions', message.get('key', '')
    else:
        return False
    if not isinstance(value, str) or not value or len(value) > MAX_MESSAGE:
        return False
    reply = subprocess.run(['gdbus','call','--session','--dest','org.cutefish.CrystalGlass',
        '--object-path','/org/cutefish/CrystalGlass','--method','org.cutefish.CrystalGlass.'+method,value],
        env=environment, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=2)
    return reply.returncode == 0 and reply.stdout.strip() == '(true,)'

def main():
    if len(sys.argv) < 2 or sys.argv[1] != ORIGIN:
        return 1
    try:
        environment = session_environment()
    except RuntimeError:
        return 1
    keys = set()
    try:
        while True:
            header = read_exact(sys.stdin.buffer, 4)
            if header is None:
                break
            size = struct.unpack('=I', header)[0]
            if size > MAX_MESSAGE or size == 0:
                break
            data = read_exact(sys.stdin.buffer, size)
            if data is None:
                break
            try:
                message = json.loads(data)
                if not isinstance(message, dict):
                    raise ValueError('object required')
                key = message.get('key', '')
                if not isinstance(key, str) or len(key) > 128:
                    raise ValueError('invalid key')
                if message.get('op') == 'clear':
                    keys.discard(key)
                else:
                    keys.add(key)
                if len(keys) > 128:
                    break
                ok = invoke(message, environment)
            except (ValueError, OSError, subprocess.SubprocessError):
                ok = False
            response = json.dumps({'ok':ok}).encode()
            sys.stdout.buffer.write(struct.pack('=I', len(response))+response)
            sys.stdout.buffer.flush()
    finally:
        for key in keys:
            try:
                invoke({'op':'clear','key':key}, environment)
            except (OSError, subprocess.SubprocessError):
                pass
    return 0

if __name__ == '__main__':
    sys.exit(main())
