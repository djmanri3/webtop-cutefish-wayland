#!/usr/bin/env python3
"""Optional network test against real YouTube in its native dark theme.
Run only in a disposable container as abc with /lsiopy/bin/python3.
Uses a fresh profile, rejects consent, plays then pauses a public test video.
"""
import asyncio
import ast
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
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
def screenshot(name):
    png = urllib.request.urlopen('http://127.0.0.1:8082/api/screenshot?display=primary',timeout=10).read()
    (ARTIFACTS/name).write_bytes(png)
    return Image.open(io.BytesIO(png)).convert('RGB')


async def run():
    width,height = screenshot('test-desktop.png').size
    assert width>=1600 and height>=1000, 'Run test container at 1600x1000 as documented in README'
    update({'enabled':True,'backgroundOnly':True,'chromiumIntegration':True,'transparency':100})
    log=open(TMP/'youtube.log','w')
    p=subprocess.Popen(['chromium','--user-data-dir='+str(TMP/'profile'),'--password-store=basic','--test-type','--window-size=1400,900','--force-dark-mode','--autoplay-policy=no-user-gesture-required','--remote-debugging-port=9227','https://www.youtube.com/watch?v=jNQXAC9IVRw'],env=env,stdout=log,stderr=log)
    try:
        await asyncio.sleep(20)
        targets=json.load(urllib.request.urlopen('http://127.0.0.1:9227/json/list'))
        page=next(t for t in targets if t.get('type')=='page')
        assert any(t.get('type')=='service_worker' and
            t.get('url','').startswith('chrome-extension://fhhplccihmngcanbokciiolfcpkdicnl/')
            for t in targets), 'YouTube extension did not load automatically through Debian launcher'
        async with websockets.connect(page['webSocketDebuggerUrl']) as ws:
            serial=0
            async def evaluate(expression):
                nonlocal serial
                serial+=1
                await ws.send(json.dumps({'id':serial,'method':'Runtime.evaluate','params':{'expression':expression,'returnByValue':True,'awaitPromise':True,'userGesture':True}}))
                while True:
                    r=json.loads(await ws.recv())
                    if r.get('id')==serial:
                        assert 'exceptionDetails' not in r.get('result',{}),r
                        return r['result']['result'].get('value')
            print('CONSENT',await evaluate("[...document.querySelectorAll('button')].filter(e=>/Reject all|Rechazar todo/i.test(e.textContent)).map(e=>{e.click();return e.textContent})"),flush=True)
            await asyncio.sleep(4)
            dark = await evaluate("({prefersDark:matchMedia('(prefers-color-scheme: dark)').matches,dark:document.documentElement.hasAttribute('dark'),background:getComputedStyle(document.querySelector('ytd-app')).backgroundColor})")
            print('DARK THEME',dark,flush=True)
            assert dark['prefersDark'] and dark['dark'], 'YouTube did not select dark theme'
            print('PLAY',await evaluate("document.querySelector('video').play().then(()=>true).catch(e=>e.message)"),flush=True)
            await asyncio.sleep(4)
            video = await evaluate("(()=>{let v=document.querySelector('video'),p=document.querySelector('#movie_player'),r=v.getBoundingClientRect(),b=p.getBoundingClientRect();return {time:v.currentTime,paused:v.paused,video:[r.x,r.y,r.width,r.height],player:[b.x,b.y,b.width,b.height],ambient:[...document.querySelectorAll('#cinematics canvas')].map(e=>{let r=e.getBoundingClientRect();return [r.x,r.y,r.width,r.height]})}})()")
            print('VIDEO',video,flush=True)
            assert video['time'] > .5 and not video['paused'], 'YouTube video did not play'
            await evaluate("scrollTo(0,0);document.querySelector('video')?.pause()")
            await asyncio.sleep(2)
            metrics=await evaluate("({w:innerWidth,h:innerHeight,media:[...document.querySelectorAll('video,img')].map(e=>{let r=e.getBoundingClientRect();return {tag:e.tagName,x:r.x,y:r.y,w:r.width,h:r.height}}).filter(r=>r.w>100&&r.y>=0&&r.y+r.h<innerHeight)})")
            print('MEDIA',metrics,flush=True)
            raw=subprocess.check_output(['gdbus','call','--session','--dest','org.cutefish.WindowDebug1','--object-path','/org/cutefish/WindowDebug1','--method','org.cutefish.WindowDebug1.ListWindows'],env=env,text=True)
            window=next(w for w in json.loads(ast.literal_eval(raw)[0]) if 'YouTube' in w['title'])
            x,y,w,h=window['contentBounds'];scale=w/metrics['w'];top=h-metrics['h']*scale
            for _ in range(40):
                if status()['protected']>=1 and status()['rectangles']>0: break
                await asyncio.sleep(.2)
            print('STATUS BEFORE PIXELS',status(),flush=True)
            assert status()['protected']>=1, 'No valid YouTube geometry after settling'
            assert status().get('textRectangles',0)>0, 'YouTube text colour geometry missing'
            glass=screenshot('actual-youtube-dark-protected.png')
            update({'enabled':False});await asyncio.sleep(.3)
            original=screenshot('actual-youtube-dark-original.png')
            update({'enabled':True})
            checked=0
            for r in metrics['media']:
                point=(int(x+(r['x']+r['w']*.5)*scale),int(y+top+(r['y']+r['h']*.5)*scale))
                a,b=glass.getpixel(point),original.getpixel(point)
                assert max(abs(a[i]-b[i]) for i in range(3))<6,(r,point,a,b)
                checked+=1
            assert checked>0 and any(r['tag']=='VIDEO' for r in metrics['media'])
            point=(x+w-25,int(y+top+200*scale))
            a,b=glass.getpixel(point),original.getpixel(point)
            assert max(b)<25 and max(abs(a[i]-b[i]) for i in range(3))>20, ('Dark background did not become transparent',a,b)
            print('PASS dark background:',b,'->',a,flush=True)
            print('PASS actual YouTube media pixels:',checked,flush=True)
        for _ in range(5):
            print('BROWSER',status(),flush=True);await asyncio.sleep(.5)
        screenshot('actual-youtube-dark-protected.png')
    finally:
        p.terminate()
        try: p.wait(timeout=10)
        except subprocess.TimeoutExpired: p.kill();p.wait()
        log.close()
        shutil.rmtree(TMP,ignore_errors=True)
asyncio.run(asyncio.wait_for(run(), timeout=120))
