// Requires tests/wayland-size.c compiled and copied to /tmp/webtop-output-size.
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const {execFileSync} = require('child_process');
const fs = require('fs');
const path = require('path');
process.chdir(path.resolve(__dirname, '..'));
const port = (fs.readFileSync('.env','utf8').match(/^WEBTOP_PORT=(\d+)/m) || [,'3001'])[1];
const nativeSize = () => execFileSync('docker', ['compose','exec','-T','-u','abc',
    '-e','XDG_RUNTIME_DIR=/config/.XDG','-e','WAYLAND_DISPLAY=cutefish-0',
    'cutefish','/tmp/webtop-output-size'], {encoding:'utf8'}).trim().split(/\s+/).map(Number);
(async () => {
    const browser = await chromium.launch({headless:true,args:['--no-sandbox']});
    try {
        const context = await browser.newContext({ignoreHTTPSErrors:true,viewport:{width:1366,height:768}});
        const page = await context.newPage();
        const response = await page.goto(`https://127.0.0.1:${port}`, {waitUntil:'domcontentloaded'});
        if (response.status() !== 200 || response.headers()['www-authenticate']) throw Error('Anonymous access failed');
        await page.waitForTimeout(12000);
        for (const viewport of [{width:1366,height:768},{width:390,height:844},{width:1920,height:1080}]) {
            await page.setViewportSize(viewport);
            let result;
            for (let i=0;i<30;i++) {
                await page.waitForTimeout(500);
                const canvas = await page.locator('canvas').evaluateAll(nodes => {
                    const c = nodes.sort((a,b) => b.width*b.height - a.width*a.height)[0];
                    return c ? [c.width,c.height] : [0,0];
                });
                const native = nativeSize();
                result = {viewport,canvas,native};
                if (native[0] === canvas[0] && native[1] === canvas[1] &&
                    Math.abs(native[0]-viewport.width) <= 4 && Math.abs(native[1]-viewport.height) <= 4) break;
            }
            console.log(JSON.stringify(result));
            if (result.native[0] !== result.canvas[0] || result.native[1] !== result.canvas[1] ||
                Math.abs(result.native[0]-viewport.width)>4 || Math.abs(result.native[1]-viewport.height)>4)
                throw Error('Native Cutefish resolution did not follow browser viewport');
            await page.screenshot({path:`.work/resize-${viewport.width}x${viewport.height}.png`});
        }
        console.log('PASS: anonymous access and real Wayland resolution for landscape, portrait and Full HD');
    } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exit(1)});
