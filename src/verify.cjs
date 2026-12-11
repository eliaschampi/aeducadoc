const assert = require('node:assert/strict');
const fs = require('node:fs');
const http = require('node:http');
const path = require('node:path');
const { chromium } = require('/usr/lib/chatgpt/resources/cua_node/lib/node_modules/playwright');

const ROOT = path.resolve(__dirname, '..');
const SHOT_DIR = process.env.SHOT_DIR || '/home/qorilux/.gemini/antigravity-cli/brain/b9a583a8-edd9-496e-b15d-97c78119b58d/scratch/verify-shots';
fs.mkdirSync(SHOT_DIR, { recursive: true });

const MIME = {
  '.html': 'text/html; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.webp': 'image/webp',
  '.png': 'image/png',
};

// Serve ROOT under /aeducadoc/ to replicate exact GitHub Pages subpath eliaschampi.github.io/aeducadoc/
function startServer() {
  return new Promise((resolve) => {
    const server = http.createServer((req, res) => {
      const urlPath = (req.url || '/').split('?')[0];
      if (!urlPath.startsWith('/aeducadoc/')) {
        res.writeHead(404);
        res.end('Not under /aeducadoc/');
        return;
      }
      let rel = urlPath.slice('/aeducadoc/'.length);
      if (!rel || rel.endsWith('/')) rel += 'index.html';
      const filePath = path.join(ROOT, rel);
      if (!filePath.startsWith(ROOT) || !fs.existsSync(filePath)) {
        res.writeHead(404);
        res.end('Not found');
        return;
      }
      const ext = path.extname(filePath);
      res.writeHead(200, { 'Content-Type': MIME[ext] || 'application/octet-stream' });
      fs.createReadStream(filePath).pipe(res);
    });
    server.listen(0, '127.0.0.1', () => {
      const { port } = server.address();
      resolve({ server, url: `http://127.0.0.1:${port}/aeducadoc/` });
    });
  });
}

(async () => {
  const { server, url } = await startServer();
  const browser = await chromium.launch({
    executablePath: '/usr/bin/brave-browser',
    headless: true,
    args: ['--no-sandbox'],
  });

  try {
    const context = await browser.newContext({ viewport: { width: 1440, height: 960 }, colorScheme: 'light' });
    const page = await context.newPage();

    const errors = [];
    const badResponses = [];
    page.on('console', (m) => { if (m.type() === 'error') errors.push(`console: ${m.text()}`); });
    page.on('pageerror', (e) => errors.push(`pageerror: ${e.message}`));
    page.on('response', (r) => { if (r.status() >= 400) badResponses.push(`${r.status()} ${r.url()}`); });

    await page.goto(url, { waitUntil: 'networkidle' });
    await page.waitForTimeout(300);

    // 1. Contract check on DOM links & text
    const linkAudit = await page.evaluate(() => {
      const links = [...document.querySelectorAll('a[href]')];
      const bad = [];
      let prodCount = 0;
      for (const a of links) {
        const href = a.getAttribute('href');
        if (href.startsWith('#')) continue;
        if (href.includes('github.com') || href.includes('localhost') || href.includes('127.0.0.1') || href.toLowerCase().endsWith('.pdf')) {
          bad.push(href);
        } else if (href.startsWith('https://carrioneduca.edu.pe/')) {
          prodCount += 1;
          if (a.getAttribute('rel') !== 'noopener noreferrer') {
            bad.push(`missing-rel:${href}`);
          }
        } else {
          bad.push(`unexpected:${href}`);
        }
      }
      const bodyText = document.body.innerText.toLowerCase();
      return {
        bad,
        prodCount,
        hasGithubWord: bodyText.includes('github'),
        hasLocalhostWord: bodyText.includes('localhost') || bodyText.includes('127.0.0.1'),
      };
    });
    assert.deepEqual(linkAudit.bad, [], `Forbidden/bad links found: ${linkAudit.bad.join(', ')}`);
    assert.equal(linkAudit.hasGithubWord, false, 'Body text should not mention GitHub');
    assert.equal(linkAudit.hasLocalhostWord, false, 'Body text should not mention localhost/127.0.0.1');
    assert.ok(linkAudit.prodCount > 250, `Expected >250 carrioneduca.edu.pe links, got ${linkAudit.prodCount}`);
    console.log(`Link audit OK: ${linkAudit.prodCount} verified carrioneduca.edu.pe links, 0 GitHub/localhost/PDF links`);

    // 2. Check no horizontal overflow at 1440px
    const overflow1440 = await page.evaluate(() => document.documentElement.scrollWidth > window.innerWidth);
    assert.equal(overflow1440, false, 'Horizontal overflow at 1440px');

    // Capture hero light
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-light-hero.png'), fullPage: false });

    // 3. Test Hero showcase tab switcher
    await page.getByRole('tab', { name: 'Caja', exact: true }).click();
    await page.waitForTimeout(200);
    const heroUrl = await page.locator('#resumen [data-frame-url-text]').textContent();
    assert.equal(heroUrl.trim(), 'carrioneduca.edu.pe/cashbox/report');
    await page.getByRole('tab', { name: 'Control de avance', exact: true }).click();
    await page.waitForTimeout(200);

    // 4. Test Milestone point click -> expands details & focuses hito-15
    await page.locator('[data-milestone-jump="hito-15"]').click();
    await page.waitForTimeout(300);
    const detailsOpen = await page.locator('#detalle-hitos').evaluate((el) => el.open);
    assert.equal(detailsOpen, true, 'Milestone details did not open');
    await page.locator('#cronologia').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-milestones.png'), fullPage: false });
    // Close milestone details again for cleaner scrolling
    await page.locator('#detalle-hitos summary').click();

    // 5. Test Section 02 Control de avance simulator & capture
    await page.locator('#avance').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.locator('#sim-minutes').fill('216');
    await page.locator('#sim-minutes').dispatchEvent('input');
    assert.match(await page.locator('#sim-badge-b').textContent(), /90 %/);
    await page.locator('#sim-minutes').fill('144');
    await page.locator('#sim-minutes').dispatchEvent('input');
    await page.locator('#sim-declare').check();
    assert.match(await page.locator('#sim-badge-b').textContent(), /Coordinación/);
    await page.locator('#sim-card, .sim-card').first().scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-avance-sim.png'), fullPage: false });

    // 6. Test Section 03 Area tabs & capture
    await page.locator('#operacion').scrollIntoViewIfNeeded();
    await page.waitForTimeout(200);
    await page.getByRole('tab', { name: 'Caja continua' }).click();
    await page.waitForTimeout(200);
    await page.getByRole('tab', { name: 'Asistencia móvil' }).click();
    await page.waitForTimeout(250);
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-operacion.png'), fullPage: false });
    await page.getByRole('tab', { name: 'Evaluaciones y rendimiento' }).click();

    // 7. Test Lightbox <dialog>
    await page.locator('#resumen [data-frame-lightbox]').click();
    await page.waitForTimeout(300);
    const lbOpen = await page.locator('#lightbox').evaluate((el) => el.open);
    assert.equal(lbOpen, true, 'Lightbox dialog did not open');
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-lightbox.png'), fullPage: false });
    await page.keyboard.press('ArrowRight');
    await page.waitForTimeout(200);
    await page.keyboard.press('Escape');
    await page.waitForTimeout(200);
    assert.equal(await page.locator('#lightbox').evaluate((el) => el.open), false, 'Lightbox did not close on Escape');

    // 8. Test Section 04 Crisis tabs + Benchmarks + X-ray & capture
    await page.locator('#ingenieria').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    await page.getByRole('tab', { name: '2. Borrar matrícula con notas' }).click();
    await page.waitForTimeout(150);
    assert.equal(await page.locator('#panel-c2').isVisible(), true);
    await page.getByRole('tab', { name: '1. Doble cobro en Caja' }).click();
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-ingenieria.png'), fullPage: false });

    // 9. Test Section 06 Commit Explorer filters & capture
    await page.locator('#registro').scrollIntoViewIfNeeded();
    await page.waitForTimeout(250);
    assert.match(await page.locator('#result-count').textContent(), /de 148 commits/);
    await page.selectOption('#commit-range', 'main');
    assert.match(await page.locator('#result-count').textContent(), /de 261 commits/);
    await page.fill('#commit-search', '8185f65');
    assert.match(await page.locator('#result-count').textContent(), /Mostrando 1 de 1 commits/);
    await page.fill('#commit-search', '');
    await page.selectOption('#commit-range', 'periodo');
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-registro.png'), fullPage: false });

    // 10. Verify every single WebP image in assets/screens loads cleanly
    const screenFiles = fs.readdirSync(path.join(ROOT, 'assets/screens')).filter((f) => f.endsWith('.webp'));
    for (const file of screenFiles) {
      const resp = await page.request.get(`${url}assets/screens/${file}`);
      assert.equal(resp.status(), 200, `Failed to load ${file}`);
    }
    console.log(`Assets OK: all ${screenFiles.length} WebP screenshots served 200 OK under /aeducadoc/`);

    // 11. Test Dark Mode capture
    await page.evaluate(() => window.scrollTo(0, 0));
    await page.locator('#theme-toggle').click();
    await page.waitForTimeout(250);
    assert.equal(await page.evaluate(() => document.documentElement.getAttribute('data-theme')), 'dark');
    await page.screenshot({ path: path.join(SHOT_DIR, 'desktop-dark-hero.png'), fullPage: false });
    await page.locator('#theme-toggle').click();

    // 12. Responsive checks (768px, 390px, 320px)
    for (const w of [768, 390, 320]) {
      await page.setViewportSize({ width: w, height: 844 });
      await page.waitForTimeout(250);
      const ovInfo = await page.evaluate(() => {
        const vw = document.documentElement.clientWidth;
        const sw = document.documentElement.scrollWidth;
        const bad = [];
        if (sw > vw) {
          for (const el of document.querySelectorAll('*')) {
            const r = el.getBoundingClientRect();
            if (r.right > vw + 1) {
              bad.push(`${el.tagName}.${el.className}(r=${Math.round(r.right)})`);
              if (bad.length >= 6) break;
            }
          }
        }
        return { vw, sw, bad };
      });
      assert.equal(ovInfo.sw <= ovInfo.vw, true, `Horizontal overflow at ${w}px: sw=${ovInfo.sw} > vw=${ovInfo.vw} [${ovInfo.bad.join(', ')}]`);
      if (w === 390) {
        await page.evaluate(() => window.scrollTo(0, 0));
        await page.waitForTimeout(150);
        await page.screenshot({ path: path.join(SHOT_DIR, 'mobile-390.png'), fullPage: false });
      }
    }

    assert.deepEqual(errors, [], `Console/page errors: ${errors.join('; ')}`);
    assert.deepEqual(badResponses, [], `Bad HTTP responses: ${badResponses.join('; ')}`);
    console.log('ALL VERIFICATION CHECKS PASSED!');
  } finally {
    await browser.close();
    server.close();
  }
})().catch((err) => {
  console.error('VERIFY FAILED:', err);
  process.exit(1);
});
