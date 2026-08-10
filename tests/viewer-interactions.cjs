const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const repo = path.resolve(__dirname, '..');
const fixture = path.join(__dirname, 'fixtures', 'complete');
const outputDir = path.join(__dirname, 'output');
const output = path.join(outputDir, 'interactions.html');
const browserCandidates = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];
const browserExecutable = browserCandidates.find(candidate => fs.existsSync(candidate));
if (!browserExecutable) throw new Error('Chrome or Edge executable not found');

fs.mkdirSync(outputDir, { recursive: true });
execFileSync('powershell.exe', [
  '-NoProfile', '-ExecutionPolicy', 'Bypass',
  '-File', path.join(repo, 'scripts', 'build-memory-viewer.ps1'),
  '-ProjectRoot', fixture, '-OutputPath', output,
], { stdio: 'inherit' });

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: browserExecutable });
  try {
    const page = await browser.newPage({ viewport: { width: 1360, height: 850 } });
    const requests = [];
    page.on('request', request => requests.push(request.url()));
    page.setDefaultTimeout(5000);
    await page.goto(pathToFileURL(output).href);

    await page.fill('#global-search', '20260810-101500-codex');
    await page.waitForSelector('#search-results:not([hidden])');
    const searchText = await page.locator('#search-results').innerText();
    if (searchText.includes('没有找到')) throw new Error('ID search failed');
    if (!searchText.includes('重要决定') || !searchText.includes('已验证事实')) {
      throw new Error('search categories are incomplete');
    }

    await page.locator('[data-work-id="20260810-101500-codex"]').first().click();
    const trace = await page.locator('#trace-view').innerText();
    if (!trace.includes('重要决定') || !trace.includes('已验证事实') || !trace.includes('历史记录')) {
      throw new Error('cross-file trace is incomplete');
    }

    await page.keyboard.press('Escape');
    if (await page.locator('#trace-view').isVisible()) throw new Error('Escape did not close trace');

    await page.getByRole('button', { name: '历史记录' }).click();
    const months = await page.locator('[data-history-month]').allTextContents();
    if (months[0] !== '2026-08' || months[1] !== '2026-07') {
      throw new Error(`history order incorrect: ${months.join(', ')}`);
    }

    await page.fill('#global-search', '绝对不存在的内容');
    await page.waitForFunction(() => document.querySelector('#search-results')?.textContent.includes('没有找到相关记忆'));
    await page.fill('#global-search', '');
    await page.waitForFunction(() => document.querySelector('#search-results')?.hidden === true);

    if (await page.evaluate(() => window.__memoryViewerXss === true)) {
      throw new Error('memory script executed');
    }
    const externalRequests = requests.filter(url => !url.startsWith('file:'));
    if (externalRequests.length) throw new Error(`external requests: ${externalRequests.join(', ')}`);

    console.log('INTERACTIONS_TEST_OK');
  }
  finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exit(1);
});
