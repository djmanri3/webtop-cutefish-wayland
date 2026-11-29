#!/usr/bin/env python3
"""Exercise the installed bridge protocol without a desktop, bus or Chromium."""
import base64
import hashlib
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
BRIDGE = ROOT/'crystal-glass/chromium-native.py'
EXTENSION = ROOT/'crystal-glass/chromium-extension'
manifest = json.loads((EXTENSION/'manifest.json').read_text())
digest = hashlib.sha256(base64.b64decode(manifest['key'])).hexdigest()[:32]
extension_id = ''.join(chr(ord('a')+int(c,16)) for c in digest)
assert extension_id == (EXTENSION/'extension-id').read_text().strip()
host = json.loads((ROOT/'crystal-glass/org.cutefish.crystal_glass.json').read_text())
origin = f'chrome-extension://{extension_id}/'
assert host['allowed_origins'] == [origin]
assert manifest['permissions'] == ['nativeMessaging']
assert set(manifest['host_permissions']) == {'https://www.youtube.com/*','https://m.youtube.com/*'}

def frame(value):
    data = json.dumps(value).encode()
    return struct.pack('=I',len(data))+data

def replies(data):
    output = []
    while data:
        assert len(data)>=4
        size, = struct.unpack('=I',data[:4])
        assert len(data)>=size+4
        output.append(json.loads(data[4:size+4]))
        data = data[size+4:]
    return output

with tempfile.TemporaryDirectory(prefix='crystal-native-protocol-') as temporary:
    directory = Path(temporary)
    fake = directory/'gdbus'
    fake.write_text('#!'+sys.executable+'\nimport json,os,sys\nwith open(os.environ["CRYSTAL_TEST_CALLS"],"a") as f: f.write(json.dumps(sys.argv[1:])+"\\n")\nprint("(true,)")\n')
    fake.chmod(0o755)
    calls = directory/'calls.jsonl'
    env = dict(os.environ,PATH=str(directory)+os.pathsep+os.environ['PATH'],
               DBUS_SESSION_BUS_ADDRESS='unix:path=/nonexistent-test-bus',CRYSTAL_TEST_CALLS=str(calls))
    def run(data, permitted=origin):
        calls.unlink(missing_ok=True)
        process = subprocess.run([sys.executable,str(BRIDGE),permitted],input=data,
                                 stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,timeout=10)
        recorded = [json.loads(line) for line in calls.read_text().splitlines()] if calls.exists() else []
        assert not process.stderr, process.stderr
        return process,replies(process.stdout),recorded
    p,output,recorded = run(frame({'op':'regions','key':'window.1','title':'fixture'}))
    assert p.returncode==0 and output==[{'ok':True}]
    assert recorded[0][-2]=='org.cutefish.CrystalGlass.UpdateBrowserRegions'
    assert recorded[-1][-2:]==['org.cutefish.CrystalGlass.ClearBrowserRegions','window.1']
    p,output,recorded = run(frame({'op':'regions','key':'window.2'})+frame({'op':'clear','key':'window.2'}))
    assert output==[{'ok':True},{'ok':True}] and len(recorded)==2
    p,output,recorded = run(frame({'op':'regions','key':'window.3'}), 'chrome-extension://unauthorized/')
    assert p.returncode==1 and not output and not recorded
    for invalid in (struct.pack('=I',1024*1024+1), struct.pack('=I',0), b'\x01\x00',struct.pack('=I',100)+b'{}'):
        p,output,recorded = run(invalid)
        assert not output and not recorded
    p,output,recorded = run(struct.pack('=I',1)+b'!'+frame(['invalid']))
    assert output==[{'ok':False},{'ok':False}] and not recorded
print('Native messaging: framing, limits, origin, EOF cleanup and extension identity passed')
