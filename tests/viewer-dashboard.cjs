const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const repo = path.resolve(__dirname, '..');
const fixture = path.join(__dirname, 'fixtures', 'complete');
const outputDir = path.join(__dirname, 'output');
const artifactDir = path.join(__dirname, 'artifacts');
const output = path.join(outputDir, 'dashboard.html');
const browserCandidates = [
  'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe',
  'C:\\Program Files (x86)\\Microsoft\\Edge\\Application\\msedge.exe',
];
const browserExecutable = browserCandidates.find(candidate => fs.existsSync(candidate));
if (!browserExecutable) throw new Error('Chrome or Edge executable not found');

fs.mkdirSync(outputDir, { recursive: true });
fs.mkdirSync(artifactDir, { recursive: true });

execFileSync('powershell.exe', [
  '-NoProfile', '-ExecutionPolicy', 'Bypass',
  '-File', path.join(repo, 'scripts', 'build-memory-viewer.ps1'),
  '-ProjectRoot', fixture, '-OutputPath', output,
], { stdio: 'inherit' });

(async () => {
  const browser = await chromium.launch({ headless: true, executablePath: browserExecutable });
  try {
    const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
    page.setDefaultTimeout(5000);
    await page.goto(pathToFileURL(output).href);
    await page.waitForSelector('#view-overview');

    if (await page.locator('#app-header').count() !== 1) throw new Error('header missing');
    if (await page.locator('#sidebar-nav').count() !== 1) throw new Error('sidebar missing');
    if (!(await page.locator('#view-overview').innerText()).includes('当前目标')) {
      throw new Error('goal missing');
    }
    if (!(await page.locator('body').innerText()).includes('记忆页面')) {
      throw new Error('Chinese content missing');
    }

    await page.getByRole('button', { name: '重要决定' }).click();
    if (!(await page.locator('#view-decisions').isVisible())) {
      throw new Error('decision view hidden');
    }
    await page.screenshot({ path: path.join(artifactDir, 'dashboard.png'), fullPage: true });

    await page.setViewportSize({ width: 390, height: 844 });
    const overflows = await page.locator('body').evaluate(el => el.scrollWidth > el.clientWidth);
    if (overflows) throw new Error('mobile overflow');

    await page.screenshot({ path: path.join(artifactDir, 'dashboard-mobile.png'), fullPage: true });
    console.log('DASHBOARD_TEST_OK');
  }
  finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exit(1);
});
