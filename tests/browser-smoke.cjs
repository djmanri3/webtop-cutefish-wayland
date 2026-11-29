// End-to-end regression: browser pointer, virtual Wayland keyboard, shell output.
// Requires Playwright + Chromium. Example:
// PLAYWRIGHT_MODULE=../.work/browser/node_modules/playwright node tests/browser-smoke.cjs
const {chromium} = require(process.env.PLAYWRIGHT_MODULE || 'playwright');
const fs = require('fs');
const {execFileSync} = require('child_process');
const path = require('path');
process.chdir(path.resolve(__dirname, '..'));
const env = Object.fromEntries(fs.readFileSync('.env', 'utf8').split('\n')
    .filter(line => line && !line.startsWith('#') && line.includes('='))
    .map(line => { const i = line.indexOf('='); return [line.slice(0, i), line.slice(i + 1)]; }));
(async () => {
    const browser = await chromium.launch({headless: true, args: ['--no-sandbox']});
    try {
        const context = await browser.newContext({
            ignoreHTTPSErrors: true,
            viewport: {width: 1600, height: 1000}
        });
        const page = await context.newPage();
        const url = `https://127.0.0.1:${env.WEBTOP_PORT || 3001}`;
        let connected = false;
        for (let attempt = 0; attempt < 30 && !connected; attempt++) {
            try { await page.goto(url, {waitUntil: 'domcontentloaded', timeout: 5000}); connected = true; }
            catch (error) { if (attempt === 29) throw error; await page.waitForTimeout(1000); }
        }
        await page.waitForTimeout(15000);
        if (await page.locator('canvas').count() < 1) throw new Error('Selkies video canvas missing');
        // Default Cutefish dock: Terminal. Its pixels are inside the video surface.
        const area = await page.locator('canvas').evaluateAll(nodes => {
            const c = nodes.sort((a,b) => b.width*b.height - a.width*a.height)[0];
            const r = c.getBoundingClientRect();
            return {x:r.x,y:r.y,width:r.width,height:r.height};
        });
        await page.mouse.click(area.x + area.width/2 - 82, area.y + area.height - 50);
        await page.waitForTimeout(4000);
        // Exercise quote, dash, slash, greater-than, backslash and Enter.
        await page.keyboard.type("printf 'wayland-selkies-ok\\n' > /config/.webtop-smoke-test", {delay: 60});
        await page.keyboard.press('Enter');
        await page.waitForTimeout(2500);
        fs.mkdirSync('.work', {recursive: true});
        await page.screenshot({path: '.work/browser-smoke.png'});
        const output = execFileSync('docker', ['compose', 'exec', '-T', 'cutefish',
            'cat', '/config/.webtop-smoke-test'], {encoding: 'utf8'}).trim();
        if (output !== 'wayland-selkies-ok') throw new Error('Browser keyboard round-trip failed');
        execFileSync('docker', ['compose', 'exec', '-T', 'cutefish', 'rm', '/config/.webtop-smoke-test']);
        // Leave the desktop ready to use after verifying the terminal.
        await page.keyboard.type('exit');
        await page.keyboard.press('Enter');
        console.log('PASS: Selkies video, pointer and keyboard punctuation through nested Wayland');
    } finally {
        await browser.close();
    }
})().catch(error => { console.error(error); process.exit(1); });
