#!/usr/bin/env python3
"""Run only inside an isolated test container, as abc with /lsiopy/bin/python3.
Uses a disposable Chromium profile and localhost fixture; never attach to a user's browser.
"""
import asyncio
import ast
import base64
import functools
import http.server
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import urllib.request
import websockets
from PIL import Image

ROOT = Path('/usr/share/cutefish-crystal-glass/chromium-extension')
SERVICE = 'org.cutefish.CrystalGlass'
OBJECT = '/org/cutefish/CrystalGlass'
TMP = Path(tempfile.mkdtemp(prefix='crystal-youtube-test-'))
ARTIFACTS = Path(os.environ.get('CRYSTAL_TEST_ARTIFACTS', '/tmp/crystal-youtube-artifacts'))
ARTIFACTS.mkdir(parents=True, exist_ok=True)
env = os.environ.copy()
pid = subprocess.check_output(['pgrep','-u',str(os.getuid()),'-f','^/usr/bin/cutefish-compositor '],text=True).split()[0]
for entry in Path('/proc',pid,'environ').read_bytes().split(b'\0'):
    if b'=' in entry:
        key,value = entry.split(b'=',1)
        if key in (b'DBUS_SESSION_BUS_ADDRESS',b'WAYLAND_DISPLAY',b'XDG_RUNTIME_DIR'):
            env[key.decode()] = value.decode()

def call(method, *args):
    result = subprocess.check_output(['gdbus','call','--session','--dest',SERVICE,'--object-path',OBJECT,
        '--method',SERVICE+'.'+method,*args],env=env,text=True)
    return result.strip()
def update(value):
    assert call('UpdateSettings',json.dumps(value)) == '(true,)'
def status():
    return json.loads(ast.literal_eval(call('GetBrowserStatus'))[0])
def windows():
    result = subprocess.check_output(['gdbus','call','--session','--dest','org.cutefish.WindowDebug1',
        '--object-path','/org/cutefish/WindowDebug1','--method','org.cutefish.WindowDebug1.ListWindows'],env=env,text=True)
    return [w for w in json.loads(ast.literal_eval(result)[0]) if w['title'].startswith('Crystal YouTube protection test')]
def screenshot(name):
    png = urllib.request.urlopen('http://127.0.0.1:8082/api/screenshot?display=primary',timeout=10).read()
    (ARTIFACTS/name).write_bytes(png)
    return Image.open(io.BytesIO(png)).convert('RGB')

# Production remains restricted to YouTube. The fixture copy changes only the
# origin allowlist so a deterministic local page can exercise the real bridge.
extension = TMP/'extension'
shutil.copytree(ROOT, extension)
manifest = json.loads((extension/'manifest.json').read_text())
manifest['host_permissions'].append('http://127.0.0.1/*')
manifest['content_scripts'][0]['matches'].append('http://127.0.0.1/*')
(extension/'manifest.json').write_text(json.dumps(manifest))
background = (extension/'background.js').read_text().splitlines()
background = ["  if (!sender.tab || sender.frameId !== 0 || !(sender.url || '').startsWith('http://127.0.0.1:')) return;"
    if 'if (!sender.tab || sender.frameId !== 0' in line else line for line in background]
(extension/'background.js').write_text('\n'.join(background))
svg = '<svg xmlns="http://www.w3.org/2000/svg" width="280" height="180"><rect width="280" height="180" fill="#777"/><rect width="80" height="180" fill="black"/><rect x="200" width="80" height="180" fill="white"/></svg>'
image = 'data:image/svg+xml;base64,'+base64.b64encode(svg.encode()).decode()
html = '''<!doctype html><meta charset="utf-8"><title>Crystal YouTube protection test</title><style>
body{margin:0;background:#222;color:#fff;font:20px sans-serif;min-height:2000px}
main{padding:24px}section{display:flex;gap:30px}img,video{display:block;width:280px;height:180px}
p{margin:20px 0}#spacer{height:160px}</style><main><h1 id="readable">YouTube: explicit media protection</h1>
<section><div><p>Gray image</p><img id="picture" src="'''+image+'''"></div><div><p>Gray playing video</p>
<video id="movie" autoplay muted playsinline></video></div></section><p>Text is preserved too.</p>
<div style="opacity:0;position:fixed;right:40px;top:200px"><svg width="48" height="48"><rect width="48" height="48" fill="white"/></svg></div><div id="spacer"></div><img id="second" src="'''+image+'''"></main><canvas hidden width="280" height="180"></canvas>
<script>const c=document.querySelector('canvas'),ctx=c.getContext('2d');function frame(t){ctx.fillStyle='#777';ctx.fillRect(0,0,280,180);ctx.fillStyle='black';ctx.fillRect(0,0,80,180);ctx.fillStyle='white';ctx.fillRect(200,0,80,180);ctx.fillStyle='#aaa';ctx.fillRect(235,20+30*Math.sin(t/800),10,10);requestAnimationFrame(frame)}frame(0);movie.srcObject=c.captureStream(20);movie.play();</script>'''
(TMP/'index.html').write_text(html)
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self,*args): pass
server = http.server.ThreadingHTTPServer(('127.0.0.1',0),functools.partial(Quiet,directory=str(TMP)))
threading.Thread(target=server.serve_forever,daemon=True).start()
url = 'http://127.0.0.1:'+str(server.server_port)+'/index.html'
log = open(TMP/'chromium.log','w+')
profile = TMP/'profile'
process = None

async def run():
    width,height = screenshot('test-desktop.png').size
    assert width>=1600 and height>=1000, 'Run test container at 1600x1000 as documented in README'
    global process
    update({'enabled':True,'backgroundOnly':True,'chromiumIntegration':True,'transparency':100,'blur':25})
    process = subprocess.Popen(['chromium','--user-data-dir='+str(profile),'--password-store=basic','--test-type',
        '--window-size=1000,700','--remote-debugging-port=9226','--load-extension='+str(extension),url],
        env=env,stdout=log,stderr=log,start_new_session=True)
    target = None
    for _ in range(60):
        try:
            targets = json.load(urllib.request.urlopen('http://127.0.0.1:9226/json/list',timeout=1))
            target = next(t for t in targets if t.get('type')=='page' and t.get('url')==url)
            break
        except (OSError,StopIteration): await asyncio.sleep(.2)
    assert target, 'Chromium did not open test page'
    async with websockets.connect(target['webSocketDebuggerUrl']) as ws:
        serial = 0
        async def command(method, params=None):
            nonlocal serial
            serial += 1
            await ws.send(json.dumps({'id':serial,'method':method,'params':params or {}}))
            while True:
                reply = json.loads(await ws.recv())
                if reply.get('id')==serial:
                    assert 'error' not in reply, reply
                    return reply.get('result',{})
        async def evaluate(expression):
            result = await command('Runtime.evaluate',{'expression':expression,'returnByValue':True})
            assert 'exceptionDetails' not in result, result
            return result['result'].get('value')
        for _ in range(80):
            current = status()
            if current['protected'] >= 1: break
            await asyncio.sleep(.2)
        else:
            print('BRIDGE STATUS', status(), 'WINDOWS', json.dumps(windows()))
            print('DOM METRICS', await evaluate('({title:document.title,w:innerWidth,h:innerHeight,ow:outerWidth,oh:outerHeight,visibility:document.visibilityState})'))
            print('TARGETS',json.load(urllib.request.urlopen('http://127.0.0.1:9226/json/list')))
            raise AssertionError('Extension did not provide valid geometry')
        assert await evaluate('movie.currentTime>0 && movie.videoWidth===280 && !movie.paused'), 'Video is not playing'
        async def compare(label):
            metrics = await evaluate("({w:innerWidth,h:innerHeight,ow:outerWidth,oh:outerHeight,text:(()=>{let r=document.createRange();r.selectNodeContents(readable);let b=r.getBoundingClientRect();return {x:b.x,y:b.y,w:b.width,h:b.height}})(),rects:['picture','movie','second'].map(id=>{let r=document.getElementById(id).getBoundingClientRect();return {id,x:r.x,y:r.y,w:r.width,h:r.height}})})")
            window = windows()[0]
            x,y,w,h = window['contentBounds']
            # Get the actual tab zoom from the extension's service worker.
            cssScale = w / metrics['w']
            top = h - metrics['h']*cssScale
            await asyncio.sleep(.4)
            protected = screenshot(label+'-protected.png')
            update({'enabled':False}); await asyncio.sleep(.25)
            original = screenshot(label+'-original.png')
            update({'enabled':True}); await asyncio.sleep(.3)
            checked = 0
            for r in metrics['rects']:
                if not (0 < r['y']+r['h']*.65 < metrics['h']): continue
                for fraction in (.12,.5,.88):
                    point = (int(x+(r['x']+r['w']*fraction)*cssScale),int(y+top+(r['y']+r['h']*.65)*cssScale))
                    a,b = protected.getpixel(point),original.getpixel(point)
                    assert max(abs(a[i]-b[i]) for i in range(3))<6, (label,r['id'],point,a,b)
                    checked += 1
            assert checked >= 3, (label,metrics)
            # Blank page background in the right margin must actually disappear.
            point = (x+w-25,int(y+top+metrics['h']*.75*cssScale))
            a,b = protected.getpixel(point),original.getpixel(point)
            assert max(b)-min(b)<5 and max(abs(a[i]-b[i]) for i in range(3))>15, ('background did not fade',a,b,point)
            point = (int(x+(metrics['w']-64)*cssScale),int(y+top+224*cssScale))
            a,b = protected.getpixel(point),original.getpixel(point)
            assert max(abs(a[i]-b[i]) for i in range(3))>15, 'Invisible SVG ancestor produced an opaque rectangle'
            t = metrics['text']
            if t['y']>=0 and t['y']+t['h']<metrics['h']:
                gaps = inks = faded = kept = 0
                for cy in range(1,int(t['h'])-1,2):
                    for cx in range(1,int(t['w'])-1,2):
                        point = (int(x+(t['x']+cx)*cssScale),int(y+top+(t['y']+cy)*cssScale))
                        a,b = protected.getpixel(point),original.getpixel(point)
                        if all(abs(channel-34)<2 for channel in b):
                            gaps += 1
                            faded += max(abs(a[i]-b[i]) for i in range(3))>15
                        if min(b)>245:
                            inks += 1
                            kept += max(abs(a[i]-b[i]) for i in range(3))<6
                assert gaps>30 and faded/gaps>.85, ('Text still has opaque black rectangles',gaps,faded)
                assert inks>10 and kept/inks>.95, ('Glyphs faded or changed colour',inks,kept)
                print('PASS:',label,'text gaps transparent, solid glyphs preserved',flush=True)
            print('PASS:',label,'gray image/video pixels intact at 100%, background transparent',flush=True)
        await compare('initial')
        # CSS transforms do not emit DOM mutations on each frame or resize.
        await evaluate("picture.style.transition='transform .6s linear';picture.style.transform='translateY(90px)'")
        await asyncio.sleep(1)
        await compare('css-animation-settled')
        await evaluate("picture.style.transform=''")
        await asyncio.sleep(1)
        await evaluate('scrollTo(0,200)'); await asyncio.sleep(.8)
        for _ in range(30):
            if status()['protected']>=1: break
            await asyncio.sleep(.2)
        await compare('scrolled')
        targets = json.load(urllib.request.urlopen('http://127.0.0.1:9226/json/list'))
        worker = next(t for t in targets if t.get('type')=='service_worker' and 'chrome-extension://' in t.get('url',''))
        async with websockets.connect(worker['webSocketDebuggerUrl']) as service_worker:
            await service_worker.send(json.dumps({'id':1,'method':'Runtime.evaluate','params':{
                'expression':"chrome.tabs.query({active:true,lastFocusedWindow:true}).then(t=>chrome.tabs.setZoom(t[0].id,1.25))",
                'awaitPromise':True,'returnByValue':True}}))
            while json.loads(await service_worker.recv()).get('id') != 1: pass
        await asyncio.sleep(1)
        for _ in range(30):
            if status()['protected']>=1: break
            await asyncio.sleep(.2)
        await compare('zoomed')
        window_info = await command('Browser.getWindowForTarget')
        await command('Browser.setWindowBounds',{'windowId':window_info['windowId'],
            'bounds':{'width':1100,'height':760}})
        await asyncio.sleep(1)
        await compare('resized')
        other = await command('Target.createTarget',{'url':'data:text/html,<title>Other tab</title><body>Unmanaged tab</body>'})
        await command('Target.activateTarget',{'targetId':other['targetId']})
        await asyncio.sleep(1.2)
        assert status()['protected']==0, 'Hidden integrated tab leaked its regions into another tab'
        await command('Target.activateTarget',{'targetId':target['id']})
        await asyncio.sleep(1)
        await compare('reactivated')
        await command('Target.closeTarget',{'targetId':other['targetId']})
        # A disconnected bridge must never leave old masks enabled.
        async with websockets.connect(worker['webSocketDebuggerUrl']) as service_worker:
            await service_worker.send(json.dumps({'id':2,'method':'Runtime.evaluate','params':{
                'expression':'send=()=>{};nativePort.disconnect();nativePort=null;', 'returnByValue':True}}))
            while json.loads(await service_worker.recv()).get('id') != 2: pass
        await asyncio.sleep(1.2)
        assert status()['protected']==0, 'Disconnected bridge retained old regions'
        fallback = screenshot('disconnected-opaque.png')
        update({'enabled':False}); await asyncio.sleep(.25)
        original = screenshot('disconnected-original.png')
        x,y,w,h = windows()[0]['contentBounds']
        point = (x+w-25,y+h-40)
        a,b = fallback.getpixel(point),original.getpixel(point)
        assert max(abs(a[i]-b[i]) for i in range(3))<6, ('Disconnected background was translucent',a,b)
        update({'enabled':True})
        print('PASS: bridge disconnect restores opaque content and background',flush=True)
        # A non-YouTube/local-integrated tab must fall back to opaque.
        await command('Page.navigate',{'url':'data:text/html,<title>Unmanaged tab</title><body style="background:gray">Opaque fallback</body>'})
        await asyncio.sleep(1.3)
        assert status()['protected']==0, 'Old tab regions survived navigation'
        print('PASS: navigation invalidates geometry and falls back to opaque',flush=True)
        await command('Browser.close')
try:
    asyncio.run(asyncio.wait_for(run(), timeout=90))
except Exception:
    log.flush(); print((TMP/'chromium.log').read_text()[-8000:])
    raise
finally:
    server.shutdown()
    if os.environ.get('CRYSTAL_TEST_KEEP'):
        print('KEPT TEST PROFILE', TMP, flush=True)
        process = None
    if process and process.poll() is None:
        process.terminate()
        try: process.wait(timeout=5)
        except subprocess.TimeoutExpired: process.kill()
    log.close()
    if not os.environ.get('CRYSTAL_TEST_KEEP'):
        shutil.rmtree(TMP,ignore_errors=True)
