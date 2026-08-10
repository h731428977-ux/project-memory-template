# Offline Project Memory Viewer Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a Windows one-click, read-only dashboard that converts the current project's `memory/` Markdown files into a standalone offline HTML viewer.

**Architecture:** A PowerShell 5.1 generator reads the known memory files as UTF-8, serializes them into a versioned data object, injects that object into a self-contained HTML template, and atomically replaces `memory-viewer.html`. The browser-side application parses the agreed Markdown structure, renders the dashboard, and provides search and work-record-ID tracing without reading or writing the filesystem.

**Tech Stack:** Windows CMD, Windows PowerShell 5.1, UTF-8 Markdown, dependency-free HTML/CSS/JavaScript, Node.js plus Playwright for automated browser verification.

The delivered dashboard includes Chinese content rendering（中文内容显示）, global text search（全局文本搜索）, category navigation, history timelines, and work-record tracing.

## Global Constraints

- Work only on branch `feature/memory-viewer`; do not merge into `main`.
- The runtime feature must not require Node.js, Python, a package install, network access, a local server, MCP, or Hook.
- `memory-viewer.html` is generated output and must not be committed.
- The page is read-only and must not expose edit, delete, save, or filesystem-write controls.
- All paths used by the launcher and generator must resolve relative to the project directory; no computer-specific absolute path may enter runtime files.
- Read Markdown as UTF-8 and preserve Chinese text, code fences, paths, and unknown content.
- Treat Markdown content as data; HTML and script text inside memory files must never execute.
- A missing `memory/` directory is fatal; a missing individual standard file is a visible non-fatal state.
- Generate through a temporary file and replace `memory-viewer.html` only after the complete output has been written successfully.
- The test-only Node.js and Playwright paths may come from the bundled Codex runtime; they must not be referenced by shipped runtime files.

---

### Task 1: Memory collection and atomic standalone generation

**Files:**
- Modify: `.gitignore`
- Create: `scripts/build-memory-viewer.ps1`
- Create: `viewer/template.html`
- Create: `tests/fixtures/complete/memory/current.md`
- Create: `tests/fixtures/complete/memory/decisions.md`
- Create: `tests/fixtures/complete/memory/facts.md`
- Create: `tests/fixtures/complete/memory/history/2026-07.md`
- Create: `tests/fixtures/complete/memory/history/2026-08.md`
- Create: `tests/fixtures/complete/memory/history/README.md`
- Create: `tests/test-generator.ps1`

**Interfaces:**
- Consumes: `-ProjectRoot <string>` and optional `-OutputPath <string>` PowerShell parameters.
- Produces: standalone HTML containing exactly one `<script id="memory-data" type="application/json">` element with schema `{ schemaVersion, projectName, generatedAt, files[] }`.
- Each `files[]` item has string properties `category`, `path`, `name`, `content`, and boolean property `missing`.
- Exit code `0` means the output was replaced successfully; non-zero means the previous output remains untouched.

- [ ] **Step 1: Add generated artifacts to Git ignore**

Append these exact entries:

```gitignore
memory-viewer.html
memory-viewer.tmp.html
tests/output/
tests/artifacts/
```

- [ ] **Step 2: Create deterministic fixture memories**

Use work record IDs `20260810-101500-codex` and `20260810-093000-claude` across the fixture files. Include Chinese text, a Windows path, a fenced code block, one `待确认` fact, and this literal hostile string in `facts.md`:

```markdown
<script>window.__memoryViewerXss = true</script>
```

`history/README.md` must contain instructional text that must not appear as a history session. July and August history files must be intentionally created in reverse lexical order by the test setup so sorting cannot rely on filesystem enumeration.

- [ ] **Step 3: Write the failing generator test**

Create `tests/test-generator.ps1` with a small assertion helper and these exact behaviors:

```powershell
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$FixtureRoot = Join-Path $PSScriptRoot 'fixtures\complete'
$OutputDir = Join-Path $PSScriptRoot 'output'
$OutputPath = Join-Path $OutputDir 'memory-viewer.html'

function Assert-True([bool]$Condition, [string]$Message) {
    if (-not $Condition) { throw $Message }
}

New-Item -ItemType Directory -Force -Path $OutputDir | Out-Null
& powershell.exe -NoProfile -ExecutionPolicy Bypass `
    -File (Join-Path $RepoRoot 'scripts\build-memory-viewer.ps1') `
    -ProjectRoot $FixtureRoot -OutputPath $OutputPath
Assert-True ($LASTEXITCODE -eq 0) 'generator returned non-zero'
Assert-True (Test-Path -LiteralPath $OutputPath) 'output was not created'

$Html = Get-Content -Raw -Encoding UTF8 -LiteralPath $OutputPath
Assert-True ($Html.Contains('id="memory-data"')) 'embedded data element missing'
Assert-True ($Html.Contains('项目记忆')) 'Chinese content missing'
Assert-True (-not $Html.Contains('history/README.md')) 'history instructions were included'

$MissingRoot = Join-Path $OutputDir 'missing-project'
New-Item -ItemType Directory -Force -Path $MissingRoot | Out-Null
Set-Content -Encoding UTF8 -LiteralPath $OutputPath -Value 'previous-good-output'
& powershell.exe -NoProfile -ExecutionPolicy Bypass `
    -File (Join-Path $RepoRoot 'scripts\build-memory-viewer.ps1') `
    -ProjectRoot $MissingRoot -OutputPath $OutputPath 2>$null
Assert-True ($LASTEXITCODE -ne 0) 'missing memory directory should fail'
Assert-True ((Get-Content -Raw -LiteralPath $OutputPath) -match 'previous-good-output') `
    'failed generation overwrote previous output'
```

- [ ] **Step 4: Run the generator test and verify the expected failure**

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test-generator.ps1
```

Expected: FAIL because `scripts/build-memory-viewer.ps1` does not exist.

- [ ] **Step 5: Implement the minimal generator and data-only template**

`scripts/build-memory-viewer.ps1` must declare:

```powershell
param(
    [Parameter(Mandatory = $true)][string]$ProjectRoot,
    [string]$OutputPath,
    [switch]$Open
)

Set-StrictMode -Version 2.0
$ErrorActionPreference = 'Stop'
```

Implement these focused functions:

```powershell
function Read-Utf8File([string]$Path) { }
function New-MemoryFileRecord([string]$Category, [string]$Path, [string]$ProjectRoot) { }
function Get-MemoryPayload([string]$ProjectRoot) { }
function ConvertTo-SafeEmbeddedJson([object]$Payload) { }
function Write-AtomicUtf8([string]$Path, [string]$Content) { }
```

Requirements:

- Normalize `$ProjectRoot` with `[IO.Path]::GetFullPath()`.
- Default `$OutputPath` to `<ProjectRoot>\memory-viewer.html`.
- Fail before writing if `<ProjectRoot>\memory` is absent. Resolve `viewer/template.html` from the generator installation root, exactly `Join-Path (Split-Path -Parent $PSScriptRoot) 'viewer\template.html'`, and fail if it is absent.
- Always create records for `current.md`, `decisions.md`, and `facts.md`; set `missing = $true` and `content = ''` for a missing standard file.
- Include only history names matching `^\d{4}-\d{2}\.md$`, sorted descending by name.
- Use `ConvertTo-Json -Depth 8 -Compress`, then escape `&`, `<`, `>`, U+2028, and U+2029 so embedded JSON cannot terminate the data script.
- Replace the literal token `__MEMORY_DATA_JSON__` in `viewer/template.html`; require exactly one occurrence.
- Write UTF-8 without BOM to `<OutputPath>.tmp`, then use `[IO.File]::Replace()` when the destination exists or `[IO.File]::Move()` when it does not.
- Delete a remaining temporary file in `finally`.
- Only when `-Open` is supplied and generation succeeded, invoke `Start-Process -FilePath $OutputPath`.

Create a minimal `viewer/template.html` containing the data element and a visible loading shell, with no external URLs:

```html
<!doctype html>
<html lang="zh-CN">
<head><meta charset="utf-8"><title>项目记忆</title></head>
<body>
  <main id="app">正在读取项目记忆……</main>
  <script id="memory-data" type="application/json">__MEMORY_DATA_JSON__</script>
</body>
</html>
```

- [ ] **Step 6: Run the generator test and verify it passes**

Run:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test-generator.ps1
```

Expected: exit `0` with no thrown assertion.

- [ ] **Step 7: Commit the generator unit**

```powershell
git add .gitignore scripts/build-memory-viewer.ps1 viewer/template.html tests
git commit -m "feat: generate standalone memory viewer data"
```

---

### Task 2: Read-only dashboard and responsive navigation

**Files:**
- Modify: `viewer/template.html`
- Create: `tests/viewer-dashboard.cjs`

**Interfaces:**
- Consumes: the Task 1 `memory-data` JSON schema.
- Produces: DOM landmarks `#app-header`, `#global-search`, `#sidebar-nav`, `#view-overview`, `#view-current`, `#view-decisions`, `#view-facts`, and `#view-history`.
- Browser functions: `parseMemoryData()`, `parseSections(markdown)`, `buildMemoryModel(payload)`, `renderOverview(model)`, `renderCategory(category, model)`, and `setActiveView(name)`.

- [ ] **Step 1: Write the failing dashboard browser test**

Create `tests/viewer-dashboard.cjs` using `require('playwright')`. Generate the fixture page by calling PowerShell, open the resulting `file:///` URL, and assert:

```javascript
const { chromium } = require('playwright');
const { execFileSync } = require('node:child_process');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

const repo = path.resolve(__dirname, '..');
const fixture = path.join(__dirname, 'fixtures', 'complete');
const output = path.join(__dirname, 'output', 'dashboard.html');

execFileSync('powershell.exe', [
  '-NoProfile', '-ExecutionPolicy', 'Bypass',
  '-File', path.join(repo, 'scripts', 'build-memory-viewer.ps1'),
  '-ProjectRoot', fixture, '-OutputPath', output,
], { stdio: 'inherit' });

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 900 } });
  await page.goto(pathToFileURL(output).href);
  await page.waitForSelector('#view-overview');
  if (await page.locator('#app-header').count() !== 1) throw new Error('header missing');
  if (await page.locator('#sidebar-nav').count() !== 1) throw new Error('sidebar missing');
  if (!(await page.locator('#view-overview').innerText()).includes('当前目标')) throw new Error('goal missing');
  if (!(await page.locator('body').innerText()).includes('记忆页面')) throw new Error('Chinese content missing');
  await page.getByRole('button', { name: '重要决定' }).click();
  if (!(await page.locator('#view-decisions').isVisible())) throw new Error('decision view hidden');
  await page.setViewportSize({ width: 390, height: 844 });
  if (await page.locator('body').evaluate(el => el.scrollWidth > el.clientWidth)) throw new Error('mobile overflow');
  await page.screenshot({ path: path.join(__dirname, 'artifacts', 'dashboard.png'), fullPage: true });
  await browser.close();
})().catch(error => { console.error(error); process.exit(1); });
```

- [ ] **Step 2: Run the dashboard test and verify the expected failure**

Run with the bundled runtime:

```powershell
$env:NODE_PATH='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' .\tests\viewer-dashboard.cjs
```

Expected: FAIL because the dashboard landmarks and renderer do not exist.

- [ ] **Step 3: Implement the dashboard shell and parser**

Replace the minimal template body with a self-contained app. Use semantic buttons for navigation and no inline event-handler attributes. Implement the declared functions with these rules:

```javascript
function parseMemoryData() {
  return JSON.parse(document.getElementById('memory-data').textContent);
}

function parseSections(markdown) {
  // Return [{ level, title, body, raw }], preserving unmatched preamble.
}

function buildMemoryModel(payload) {
  // Return { projectName, generatedAt, current, decisions, facts, history, allRecords }.
}
```

- Render user content only through `textContent`; never assign memory text to `innerHTML`.
- Treat headings beginning with `## ` as record boundaries in decisions, facts, and history.
- Do not count the template empty-state sentences as records.
- Sort history files by month descending and entries within each file in source order.
- Show explicit empty states for missing, empty, and unstructured files.
- Build the desktop sidebar and a narrow-screen navigation button using CSS media queries at `760px`.
- Use system fonts, high-contrast colors, visible keyboard focus, and a blue-gray dashboard theme matching the approved layout A.

- [ ] **Step 4: Run the dashboard test and verify it passes**

Run the exact Node command from Step 2.

Expected: exit `0` and `tests/artifacts/dashboard.png` exists.

- [ ] **Step 5: Inspect the generated screenshot**

Open `tests/artifacts/dashboard.png` with the local image viewer. Confirm readable Chinese, no clipped content, a visible sidebar at desktop width, and no horizontal overflow at mobile width. If any check fails, adjust only `viewer/template.html` and rerun Step 4.

- [ ] **Step 6: Commit the dashboard unit**

```powershell
git add viewer/template.html tests/viewer-dashboard.cjs
git commit -m "feat: render memory dashboard"
```

---

### Task 3: Search, history timeline, work-record tracing, and hostile-content safety

**Files:**
- Modify: `viewer/template.html`
- Create: `tests/viewer-interactions.cjs`

**Interfaces:**
- Consumes: `model.allRecords[]` entries shaped as `{ category, path, title, text, workIds[] }`.
- Produces: functions `normalizeSearchText(value)`, `filterRecords(query, records)`, `showSearchResults(query)`, `showTrace(workId)`, and `renderHistoryTimeline(history)`.
- Produces DOM landmarks `#search-results`, `#trace-view`, `#trace-title`, and `[data-work-id]` buttons.

- [ ] **Step 1: Write the failing interaction and safety test**

Create `tests/viewer-interactions.cjs` using the same generation and Playwright setup as Task 2. Assert:

```javascript
await page.goto(pathToFileURL(output).href);
await page.fill('#global-search', '20260810-101500-codex');
await page.waitForSelector('#search-results:not([hidden])');
if ((await page.locator('#search-results').innerText()).includes('没有找到')) throw new Error('ID search failed');

await page.locator('[data-work-id="20260810-101500-codex"]').first().click();
const trace = await page.locator('#trace-view').innerText();
if (!trace.includes('重要决定') || !trace.includes('已验证事实') || !trace.includes('历史记录')) {
  throw new Error('cross-file trace is incomplete');
}

await page.getByRole('button', { name: '历史记录' }).click();
const months = await page.locator('[data-history-month]').allTextContents();
if (months[0] !== '2026-08' || months[1] !== '2026-07') throw new Error('history order incorrect');

if (await page.evaluate(() => window.__memoryViewerXss === true)) throw new Error('memory script executed');
const externalRequests = requests.filter(url => !url.startsWith('file:'));
if (externalRequests.length) throw new Error(`external requests: ${externalRequests.join(', ')}`);
```

Also assert that searching a nonexistent phrase shows “没有找到相关记忆”, clearing the search restores the prior view, and pressing `Escape` closes the trace view.

- [ ] **Step 2: Run the interaction test and verify the expected failure**

Run:

```powershell
$env:NODE_PATH='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
& 'C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe' .\tests\viewer-interactions.cjs
```

Expected: FAIL because search and trace landmarks do not exist.

- [ ] **Step 3: Implement search and tracing with text-only rendering**

Implement:

```javascript
function normalizeSearchText(value) {
  return String(value || '').normalize('NFKC').toLocaleLowerCase('zh-CN');
}

function filterRecords(query, records) {
  const needle = normalizeSearchText(query).trim();
  return needle ? records.filter(record => normalizeSearchText(
    [record.title, record.text, record.path, ...record.workIds].join('\n')
  ).includes(needle)) : [];
}
```

- Debounce search input by `120ms`.
- Display matching category and path with each result.
- Convert recognized work IDs to keyboard-accessible `<button data-work-id="...">` elements.
- `showTrace(workId)` filters `allRecords`, groups results by category, updates `#trace-title`, and focuses the trace heading.
- History month headings use `data-history-month` and remain sorted descending.
- Add an `Escape` listener to close search results or the trace view without reloading.
- Use `textContent` and DOM element creation for every memory-derived value.

- [ ] **Step 4: Run both browser tests and verify they pass**

```powershell
$env:NODE_PATH='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
$Node='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
& $Node .\tests\viewer-dashboard.cjs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Node .\tests\viewer-interactions.cjs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Expected: both commands exit `0` and no external request or script-execution assertion fires.

- [ ] **Step 5: Commit the interaction unit**

```powershell
git add viewer/template.html tests/viewer-interactions.cjs
git commit -m "feat: add memory search and session tracing"
```

---

### Task 4: One-click Windows launcher, documentation, and full delivery verification

**Files:**
- Create: `打开记忆页面.cmd`
- Create: `tests/test-launcher.ps1`
- Modify: `README.md`
- Modify: `memory/README.md`

**Interfaces:**
- Consumes: Task 1 generator parameters `-ProjectRoot` and `-Open`.
- Produces: a double-clickable launcher that returns the generator exit code and opens the page only on success.
- Documents: installation, one-click usage, generated-file behavior, compatibility, and troubleshooting.

- [ ] **Step 1: Write the failing launcher contract test**

Create `tests/test-launcher.ps1`:

```powershell
$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$LauncherPath = Join-Path $RepoRoot '打开记忆页面.cmd'
if (-not (Test-Path -LiteralPath $LauncherPath)) { throw 'launcher missing' }
$Launcher = Get-Content -Raw -LiteralPath $LauncherPath
foreach ($Required in @('%~dp0', 'build-memory-viewer.ps1', '-ProjectRoot', '-Open', 'pause')) {
    if (-not $Launcher.Contains($Required)) { throw "launcher missing: $Required" }
}
if ($Launcher -match '[A-Z]:\\Users\\') { throw 'launcher contains an absolute user path' }
```

- [ ] **Step 2: Run the launcher test and verify the expected failure**

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test-launcher.ps1
```

Expected: FAIL with `launcher missing`.

- [ ] **Step 3: Implement the launcher**

Create `打开记忆页面.cmd` with this control flow:

```bat
@echo off
setlocal
chcp 65001 >nul
set "PROJECT_ROOT=%~dp0"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%PROJECT_ROOT%scripts\build-memory-viewer.ps1" -ProjectRoot "%PROJECT_ROOT%" -Open
if errorlevel 1 (
  echo.
  echo 记忆页面生成失败，请查看上面的错误信息。
  pause
  exit /b 1
)
exit /b 0
```

- [ ] **Step 4: Run all automated tests**

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test-generator.ps1
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\tests\test-launcher.ps1
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$env:NODE_PATH='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\node_modules'
$Node='C:\Users\Administrator\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin\node.exe'
& $Node .\tests\viewer-dashboard.cjs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $Node .\tests\viewer-interactions.cjs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
```

Expected: all four test programs exit `0`.

- [ ] **Step 5: Update usage documentation**

Add a “记忆查看页面” section to `README.md` covering:

```markdown
## 记忆查看页面

Windows 用户双击 `打开记忆页面.cmd`，程序会读取当前项目最新的 `memory/`，生成 `memory-viewer.html` 并自动打开。生成过程不启动后台服务，页面打开后可以断网使用。

页面提供总览、当前状态、重要决定、已验证事实、历史时间线、全文搜索和工作记录 ID 溯源。页面只读，不会修改记忆文件。
```

Update the copied-project tree to include the launcher, `scripts/`, and `viewer/`. Add one line to `memory/README.md` explaining that the page is a read-only view and `MEMORY_RULES.md` remains the source of behavior rules.

- [ ] **Step 6: Generate and inspect the real repository page**

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\build-memory-viewer.ps1 -ProjectRoot . -OutputPath .\memory-viewer.html
```

Expected: exit `0`, `memory-viewer.html` exists locally, and `git status --short` does not list it. Open the file in the default browser and verify the five navigation destinations, search, and empty-state display for the repository's template memories.

- [ ] **Step 7: Commit launcher and documentation**

```powershell
git add 打开记忆页面.cmd tests/test-launcher.ps1 README.md memory/README.md
git commit -m "docs: add one-click memory viewer usage"
```

- [ ] **Step 8: Run final repository verification**

Run the full command block from Step 4 again, followed by:

```powershell
git diff --check main...HEAD
git status --short --branch
git log --oneline main..HEAD
```

Expected: all tests pass, `git diff --check` produces no output, the working tree is clean, and the branch contains the design plus implementation commits.

- [ ] **Step 9: Push the feature branch without merging**

```powershell
git push -u origin feature/memory-viewer
gh repo view h731428977-ux/project-memory-template --json url,visibility,defaultBranchRef
```

Expected: push succeeds, the remote branch exists, repository visibility remains `PUBLIC`, and `main` remains the default branch.
