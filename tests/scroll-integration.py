"""Check wheel events through Selkies, Pixelflux, Cutefish and a temporary Chromium."""
import asyncio
import json
import os
from pathlib import Path
import shutil
import signal
import sys
import subprocess
import tempfile
import time
import urllib.parse
import urllib.request
import websockets

profile = tempfile.mkdtemp(prefix="chromium-webtop-test-")
log = tempfile.TemporaryFile(mode="w+")
proot = "--proot" in sys.argv
launcher = ["selkies-proot", "run", "chrome"] if proot else ["chromium"]
process = subprocess.Popen(launcher + [ "--user-data-dir=" + profile, "--enable-automation",
    "--no-first-run", "--no-default-browser-check", "--remote-debugging-address=127.0.0.1", "--remote-debugging-port=9223",
    "about:blank",
], stdout=log, stderr=log, start_new_session=True)

async def check(target):
    async with websockets.connect(target["webSocketDebuggerUrl"], max_size=10 * 1024 * 1024) as socket:
        sequence = 0
        async def command(method, params=None):
            nonlocal sequence
            sequence += 1
            await socket.send(json.dumps({"id": sequence, "method": method, "params": params or {}}))
            while True:
                reply = json.loads(await asyncio.wait_for(socket.recv(), 10))
                if reply.get("id") == sequence:
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    return reply.get("result", {})
        args = (await command("Browser.getBrowserCommandLine"))["arguments"]
        assert "--user-data-dir=" + profile in args, "Debug port belongs to a different browser"
        assert "--no-sandbox" in args, "Missing automatic container sandbox workaround"
        assert "--ozone-platform=wayland" in args, "Chromium is not using native Wayland"
        await command("Runtime.evaluate", {"expression": "document.body.innerHTML='<div style=height:20000px;width:20000px></div>';window.events=[];addEventListener('wheel',e=>events.push({x:e.deltaX,y:e.deltaY,legacy:e.wheelDeltaY}),{passive:true});scrollTo(2000,2000)"})
        bounds = await command("Browser.getWindowForTarget")
        await command("Browser.setWindowBounds", {"windowId": bounds["windowId"], "bounds": {"windowState": "maximized"}})
        await command("Page.bringToFront")
        await asyncio.sleep(0.5)
        bounds = (await command("Browser.getWindowForTarget"))["bounds"]
        x = bounds["left"] + bounds["width"] // 2
        y = bounds["top"] + bounds["height"] // 2
        async with websockets.connect('ws://127.0.0.1:8082/api/websockets',max_size=1048576) as control:
            # Drain initial server messages while the input handler starts.
            async def drain():
                async for msg in control: pass
            reader = asyncio.create_task(drain())
            await asyncio.sleep(0.5)
            async def events():
                result = await command("Runtime.evaluate", {"expression": "events.splice(0)", "returnByValue": True})
                return result["result"].get("value", [])
            async def pulse(mask):
                await events()
                for message in [f'm,{x},{y},0,0',f'm,{x},{y},{mask},1',f'm,{x},{y},0,0']:
                    await control.send(message)
                await asyncio.sleep(0.15)
                return await events()
            first = await pulse(8)
            print("WHEEL", first, flush=True)
            assert len(first) == 1 and first[0]["y"] == 120 and first[0]["legacy"] == -120, first
            second = await pulse(8)
            print("REPEAT", second, flush=True)
            assert len(second) == 1 and second[0]["y"] == first[0]["y"], second
            horizontal = await pulse(128)
            print("HORIZONTAL", horizontal, flush=True)
            assert len(horizontal) == 1 and horizontal[0]["x"] == 120 and horizontal[0]["y"] == 0, horizontal
            await asyncio.sleep(0.5)
            position = (await command("Runtime.evaluate", {"expression": "[scrollX,scrollY]", "returnByValue": True}))["result"]["value"]
            await asyncio.sleep(0.5)
            settled = (await command("Runtime.evaluate", {"expression": "[scrollX,scrollY]", "returnByValue": True}))["result"]["value"]
            assert all(abs(a-b) <= 1 for a,b in zip(position,settled)), (position,settled)
            await events()
            await control.send('sf,12,12')
            await control.send('sfe')
            await asyncio.sleep(0.15)
            precise = await events()
            print("PRECISE_12PX", precise, flush=True)
            assert precise and abs(precise[0]["x"]-12) < 0.1 and abs(precise[0]["y"]-12) < 0.1, precise
            print("PASS: normal wheel unchanged; precise 12px scrolling stays 12px instead of 144px", flush=True)
            reader.cancel()
        await command("Browser.close")

try:
    target = None
    for _ in range(40):
        if process.poll() is not None and not proot:
            raise RuntimeError("Chromium exited before opening its window")
        try:
            with urllib.request.urlopen("http://127.0.0.1:9223/json/list", timeout=1) as response:
                target = next(t for t in json.load(response) if t.get("type") == "page")
            break
        except (OSError, StopIteration):
            time.sleep(0.25)
    if not target:
        raise RuntimeError("Chromium did not start")
    asyncio.run(check(target))
except Exception:
    log.seek(0)
    print(log.read()[-5000:])
    raise
finally:
    if process.poll() is None:
        try:
            process.wait(timeout=3)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
            try:
                process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                os.killpg(process.pid, signal.SIGKILL)
                process.wait()
    # proot-apps may detach after launch when its relay is already active.
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except ProcessLookupError:
        pass
    log.close()
    shutil.rmtree(profile, ignore_errors=True)
