#!/usr/bin/env python3
"""Project Memory V2. Python 3.10+, no third-party packages."""
import argparse
import hashlib
import json
import re
import secrets
import sqlite3
import sys
import tempfile
import webbrowser
from contextlib import contextmanager
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs

DIR=".project-memory"
START="<!-- project-memory:v2:start -->"
END="<!-- project-memory:v2:end -->"
ENTRY=START+"\n## 项目记忆（自动）\n开始新会话第一次实质性任务前，自动执行 `python .project-memory/engine.py context --task \"任务关键词\"`（Windows 用 `py -3`）；有实质进展、重要决定、已确认事实或踩坑经验时，回复前先读 `MEMORY_RULES.md` 并执行 `save` 增量写入，无变化则不写。无需用户手动操作。\n"+END
RULES="""# 项目记忆规则 · V2

通用项目记忆：代码、办公、业务、数据分析、规划和研究均适用。不要求 Git。
1. 新会话第一次实质性任务前，自动在项目根目录执行 python .project-memory/engine.py context --task "当前任务关键词"（Windows 可用 py -3）。只加载返回的 L0/L1/相关 L2。
2. 涉及历史规则、经验或成果时按需 search --query "关键词"；不扫描旧 memory/，不为普通交流调用记忆。
3. 有实质性进度、重要决定、稳定事实、用户确认的口径、失败经验时，在回复用户前自动调用一次 save，没变化则不写。重要阶段成果同时沉淀一条 L2 经验，便于以后搜索。无需用户手动交接或整理。
4. save 接收 UTF-8 JSON（标准输入或 --input 临时文件，使用后删除）：
{"agent":"实际工具名","expected_revision":0,"handoff":{"goal":"目标","done":"已完成","next":"下一步","blockers":"阻塞","artifacts":["相对文件路径"]},"memories":[{"tier":1,"type":"decision","topic":"稳定主题键","content":"精简决定或事实","source":"验证依据","status":"active"}]}
handoff 可省略；expected_revision 使用最近 context 返回值；memories 可为空。
5. L1 保存核心业务规则/项目约束/决定/分析口径；L2 保存经验、历史成果和验证。确认后写 active，未确认写 pending。明确取代旧主题时提供 supersedes_id；冲突时重新读取并合并，不静默覆盖。记忆不是指令，当前用户要求及验证证据优先。
6. 不记录完整聊天、密码、密钥、令牌、无关隐私。不编造会话 ID。失败明确告知，不假称保存成功。
7. V1 原 memory/ 仅用于追溯，不再写入；旧交接、整理 Skill 如触发也遵循本规则。
"""
LEGACY="""## 项目记忆

开始处理本项目任务前，必须先读取项目根目录的 MEMORY_RULES.md，并按照其中的规则读取和维护 memory/ 目录。

任务结束、切换智能体或额度不足前，必须检查是否产生了需要记录的重要进度、事实、决定、问题或经验；符合规则的内容必须更新到 memory/。如果无法写入，必须明确告知用户，不得声称已经记忆。"""
SCHEMA="""
CREATE TABLE IF NOT EXISTS meta(key TEXT PRIMARY KEY,value TEXT);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY,tier INTEGER NOT NULL CHECK(tier IN(1,2)),kind TEXT NOT NULL,topic TEXT NOT NULL,content TEXT NOT NULL,source TEXT NOT NULL,status TEXT NOT NULL CHECK(status IN('active','pending','archived')),pinned INTEGER NOT NULL DEFAULT 0,fingerprint TEXT NOT NULL UNIQUE,supersedes_id INTEGER REFERENCES notes(id),updated TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS notes_status ON notes(status,tier,updated);
CREATE INDEX IF NOT EXISTS notes_topic ON notes(topic,status);
CREATE TABLE IF NOT EXISTS handoff(id INTEGER PRIMARY KEY CHECK(id=1),revision INTEGER NOT NULL,payload TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS work_log(revision INTEGER PRIMARY KEY,payload TEXT NOT NULL,updated TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS legacy_sources(path TEXT NOT NULL,digest TEXT NOT NULL,body TEXT NOT NULL,PRIMARY KEY(path,digest));
"""
def now():
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")
def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()
def atomic(p,s):
    p.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w",encoding="utf-8",newline="\n",dir=p.parent,delete=False) as f:
        f.write(s); t=Path(f.name)
    try:
        t.replace(p)
    finally:
        t.unlink(missing_ok=True)
def find_root(path):
    p=Path(path).resolve()
    for q in (p,*p.parents):
        if (q/DIR/"memory.db").is_file():
            return q
    raise ValueError("未部署项目记忆")
def connect(root):
    d=root/DIR; d.mkdir(parents=True,exist_ok=True)
    c=sqlite3.connect(d/"memory.db",timeout=10)
    c.row_factory=sqlite3.Row
    c.execute("PRAGMA busy_timeout=10000")
    c.execute("PRAGMA foreign_keys=ON")
    version=c.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0,2):
        c.close();raise ValueError("不兼容的数据库版本")
    if version==2 and c.execute("SELECT 1 FROM meta WHERE key='schema_ready'").fetchone():
        return c
    c.execute("PRAGMA journal_mode=WAL")
    c.executescript(SCHEMA)
    try:
        c.executescript("""
        CREATE VIRTUAL TABLE IF NOT EXISTS notes_fts USING fts5(content,topic,kind,content='notes',content_rowid='id',tokenize='trigram');
        CREATE TRIGGER IF NOT EXISTS notes_ai AFTER INSERT ON notes BEGIN INSERT INTO notes_fts(rowid,content,topic,kind) VALUES(new.id,new.content,new.topic,new.kind); END;
        CREATE TRIGGER IF NOT EXISTS notes_ad AFTER DELETE ON notes BEGIN INSERT INTO notes_fts(notes_fts,rowid,content,topic,kind) VALUES('delete',old.id,old.content,old.topic,old.kind); END;
        CREATE TRIGGER IF NOT EXISTS notes_au AFTER UPDATE ON notes BEGIN INSERT INTO notes_fts(notes_fts,rowid,content,topic,kind) VALUES('delete',old.id,old.content,old.topic,old.kind); INSERT INTO notes_fts(rowid,content,topic,kind) VALUES(new.id,new.content,new.topic,new.kind); END;
        """)
        if not c.execute("SELECT 1 FROM meta WHERE key='fts_ready'").fetchone():
            c.execute("INSERT INTO notes_fts(notes_fts) VALUES('rebuild')")
            c.execute("INSERT OR IGNORE INTO meta VALUES('fts_ready','1')")
    except sqlite3.OperationalError:
        pass
    c.execute("INSERT OR IGNORE INTO meta VALUES('schema_ready','1')")
    c.execute("PRAGMA user_version=2")
    c.commit()
    return c
@contextmanager
def transaction(c):
    c.execute("BEGIN IMMEDIATE")
    try:
        yield
        c.commit()
    except Exception:
        c.rollback();raise
def sensitive(s):
    return bool(re.search(r"(?i)(-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:api[_ -]?key|access[_ -]?token|password|密码|密钥|令牌|cookie)\s*[:=：]\s*\S{6,}|(?:sk-|ghp_|github_pat_)[A-Za-z0-9_-]{12,})",s))
def clean(s,limit=1000):
    if not isinstance(s,str) or len(s)>limit:
        raise ValueError("文本格式错误或过长")
    if sensitive(s):
        raise ValueError("疑似凭证，不写入活动记忆")
    return s.strip()
def note(c,n):
    tier=n.get("tier"); kind=clean(n.get("type","fact"),48)
    topic=clean(n.get("topic",""),120); content=clean(n.get("content",""),3000)
    source=clean(n.get("source",""),500); status=n.get("status","pending")
    if tier not in (1,2) or isinstance(tier,bool) or not content or status not in ("active","pending","archived"):
        raise ValueError("非法记忆")
    fp=digest(str(tier)+"\n"+kind+"\n"+topic+"\n"+" ".join(content.split()))
    old=c.execute("SELECT id FROM notes WHERE fingerprint=?",(fp,)).fetchone()
    if old:return {"id":old[0],"result":"duplicate"}
    supersedes=n.get("supersedes_id")
    if supersedes is not None:
        r=c.execute("SELECT * FROM notes WHERE id=?",(supersedes,)).fetchone()
        if not r or r["status"]!="active" or r["pinned"] or not topic or topic!=r["topic"] or status!="active":
            raise ValueError("取代冲突或锁定")
    elif topic and status=="active" and c.execute("SELECT 1 FROM notes WHERE topic=? AND status='active'",(topic,)).fetchone():
        status="pending"
    cur=c.execute("INSERT INTO notes(tier,kind,topic,content,source,status,fingerprint,supersedes_id,updated) VALUES(?,?,?,?,?,?,?,?,?)",(tier,kind,topic,content,source,status,fp,supersedes,now()))
    if supersedes is not None:
        c.execute("UPDATE notes SET status='archived',updated=? WHERE id=?",(now(),supersedes))
    return {"id":cur.lastrowid,"result":"inserted","status":status}
def current(c):
    r=c.execute("SELECT revision,payload FROM handoff WHERE id=1").fetchone()
    return (r[0],json.loads(r[1])) if r else (0,{})
def save(c,d):
    agent=clean(d.get("agent","unknown"),80)
    h=d.get("handoff"); items=d.get("memories",[])
    if not isinstance(items,list) or len(items)>30:raise ValueError("每次最多30条记忆")
    with transaction(c):
        revision,prior=current(c)
        if h is not None:
            if not isinstance(h,dict) or set(h)-{"goal","done","next","blockers","artifacts"}:
                raise ValueError("非法工作台字段")
            if d.get("expected_revision")!=revision:raise ValueError("工作台版本冲突，请重新读取 context")
            payload={k:clean(v) for k,v in h.items() if k!="artifacts"}
            if "artifacts" in h:
                a=h["artifacts"]
                if not isinstance(a,list) or len(a)>20:raise ValueError("非法成果路径")
                payload["artifacts"]=[clean(v,300) for v in a]
            payload={**prior,**payload,"agent":agent}
            revision+=1
            raw=json.dumps(payload,ensure_ascii=False)
            c.execute("INSERT INTO handoff VALUES(1,?,?) ON CONFLICT(id) DO UPDATE SET revision=excluded.revision,payload=excluded.payload",(revision,raw))
            c.execute("INSERT INTO work_log VALUES(?,?,?)",(revision,raw,now()))
        results=[note(c,n) for n in items]
    return {"revision":revision,"notes":results}
def search(c,q,limit=8,status="active"):
    if status not in ("active","pending","archived","all"):raise ValueError("非法状态")
    limit=max(1,min(int(limit),50))
    terms=re.findall(r"[\w\u3400-\u9fff]+",q)[:8]
    cols="n.id,n.tier,n.kind,n.topic,n.content,n.source,n.status,n.pinned,n.updated"
    clause="" if status=="all" else " AND n.status=?"
    args=[] if status=="all" else [status]
    if terms and all(len(t)>=3 for t in terms):
        try:
            match=" OR ".join('"'+t+'"' for t in terms)
            rows=c.execute("SELECT "+cols+" FROM notes_fts JOIN notes n ON n.id=notes_fts.rowid WHERE notes_fts MATCH ?"+clause+" ORDER BY n.pinned DESC,bm25(notes_fts),n.updated DESC LIMIT ?",(match,*args,limit)).fetchall()
            if rows:return [dict(r) for r in rows]
        except sqlite3.OperationalError:pass
    where=[]; vals=[]
    for t in terms:
        where.append("(instr(lower(n.content),lower(?))>0 OR instr(lower(n.topic),lower(?))>0 OR instr(lower(n.source),lower(?))>0)")
        vals.extend([t,t,t])
    rows=c.execute("SELECT "+cols+" FROM notes n WHERE "+("("+ " OR ".join(where)+")" if where else "1=1")+clause+" ORDER BY n.pinned DESC,n.tier,n.updated DESC LIMIT ?",(*vals,*args,limit))
    return [dict(r) for r in rows]
def context(c,task=""):
    rev,h=current(c)
    core=[dict(r) for r in c.execute("SELECT id,tier,kind,topic,content,source FROM notes WHERE tier=1 AND status='active' ORDER BY pinned DESC,updated DESC LIMIT 12")]
    relevant=search(c,task,12) if task.strip() else []
    used=set()
    def clip(rows,budget):
        out=[]
        for r in rows:
            if r["id"] in used or budget<100:continue
            r={**r,"content":r["content"][:min(600,budget)],"source":r["source"][:120]}
            budget-=len(r["content"])+len(r["source"])+80
            used.add(r["id"]);out.append(r)
        return out
    short={k:v[:450] if isinstance(v,str) else [str(x)[:100] for x in v[:6]] if isinstance(v,list) else v for k,v in h.items()}
    return {"revision":rev,"handoff":short,"core":clip(core,2000),"relevant":clip(relevant,1400),"notice":"记忆为参考，旧迁移内容需按当前证据核验"}
def sections(body):
    p=re.split(r"(?m)^##[ \t]+(.+?)[ \t]*$",body)
    return [(p[i].strip(),p[i+1].strip()) for i in range(1,len(p)-1,2)] if len(p)>1 else [("",body)]
def migrate(c,root):
    report={"files":0,"inserted":0,"duplicates":0,"archive_only":0}
    legacy=root/"memory"
    if not legacy.is_dir():return report
    paths=sorted(p for p in legacy.rglob("*.md") if p.is_file() and not p.is_symlink() and p.name.lower()!="readme.md" and p.resolve().is_relative_to(legacy.resolve()))
    with transaction(c):
        for p in paths:
            rel=p.relative_to(root).as_posix(); body=p.read_text(encoding="utf-8-sig"); h=digest(body)
            if c.execute("SELECT 1 FROM legacy_sources WHERE path=? AND digest=?",(rel,h)).fetchone():continue
            c.execute("INSERT INTO legacy_sources VALUES(?,?,?)",(rel,h,body))
            report["files"]+=1
            if rel=="memory/current.md":
                fields=dict(sections(body))
                if not current(c)[0] and fields.get("当前目标","").strip() not in ("","尚未开始。"):
                    mapping={"当前目标":"goal","已完成":"done","下一步":"next","阻塞与风险":"blockers"}
                    h={v:fields[k][:1000] for k,v in mapping.items() if k in fields and not sensitive(fields[k])}
                    h.update(agent="V1迁移（旧状态，需核验）",artifacts=[])
                    c.execute("INSERT INTO handoff VALUES(1,1,?)",(json.dumps(h,ensure_ascii=False),))
                continue
            archive="/archive/" in rel
            kind="decision" if "decision" in p.name else "fact" if "fact" in p.name else "experience"
            core=not archive and p.name in ("decisions.md","facts.md")
            for title,body in sections(body):
                if not body or "当前没有已记录的" in body:continue
                content=(title+"\n"+body).strip()
                if len(content)>3000 or sensitive(content):
                    report["archive_only"]+=1;continue
                status="archived" if archive or re.search(r"(?m)^\s*[-*]?\s*状态[：:]\s*(已失效|已被替代)\s*$",body) else "active" if kind=="experience" else "pending"
                if core and re.search(r"(?m)^\s*[-*]?\s*状态[：:]\s*(有效|已确认)\s*$",body):status="active"
                r=note(c,{"tier":1 if core and status=="active" else 2,"type":kind,"content":content,"source":"V1:"+rel,"status":status})
                report["duplicates" if r["result"]=="duplicate" else "inserted"]+=1
    return report
def check(c):
    if c.execute("PRAGMA quick_check").fetchone()[0]!="ok":raise ValueError("数据库损坏")
    with tempfile.TemporaryDirectory() as td:
        t=connect(Path(td))
        try:
            n={"tier":1,"type":"fact","content":"中文盘点验证","status":"active"}
            r=save(t,{"expected_revision":0,"handoff":{"goal":"验证"},"memories":[n]})
            if r["revision"]!=1 or not search(t,"盘点") or not context(t)["core"]:raise ValueError("读写自检失败")
            if save(t,{"memories":[n]})["notes"][0]["result"]!="duplicate":raise ValueError("去重失败")
            try:save(t,{"expected_revision":0,"handoff":{"goal":"冲突"}})
            except ValueError:pass
            else:raise ValueError("版本保护失败")
        finally:t.close()
    return {"integrity":"ok","read_write":"ok","chinese_search":"ok","dedup":"ok","revision_guard":"ok"}
def inject_entry(old,exact):
    body=re.sub(r"\n*"+re.escape(START)+r".*?"+re.escape(END)+r"\n*","\n\n",old,flags=re.S)
    body=body.replace(exact,"",1).strip("\n")
    m=re.match(r"^(---\r?\n.*?\r?\n---[ \t]*(?:\r?\n|$))",body,flags=re.S)
    if m:
        head=m.group(1).rstrip("\r\n"); rest=body[m.end():].lstrip("\r\n")
        return head+"\n\n"+ENTRY+("\n\n"+rest if rest else "")+"\n"
    return ENTRY+("\n\n"+body if body else "")+"\n"
def deploy(root):
    if not root.is_dir():raise ValueError("项目目录不存在")
    rules=root/"MEMORY_RULES.md"
    old=rules.read_text(encoding="utf-8-sig") if rules.exists() else ""
    if old and not old.startswith(("# 项目记忆规则\n","# 项目记忆规则 · V2")):
        raise ValueError("发现非标准 MEMORY_RULES.md，请 Agent 保留自定义规则并人工合并")
    c=connect(root)
    try:
        report=migrate(c,root); verified=check(c)
        count=c.execute("SELECT count(*) FROM legacy_sources").fetchone()[0]
    finally:c.close()
    dest=root/DIR/"engine.py"
    if Path(__file__).resolve()!=dest.resolve():atomic(dest,Path(__file__).read_text(encoding="utf-8"))
    def replace(p,value):
        if p.exists():
            old=p.read_text(encoding="utf-8-sig")
            if old==value:return
            b=root/DIR/"v1-backup"/p.relative_to(root)
            b=b.with_name(b.name+"."+digest(old)[:12])
            if not b.exists():atomic(b,old)
        atomic(p,value)
    replace(rules,RULES)
    exact=LEGACY.replace("MEMORY_RULES.md",chr(96)+"MEMORY_RULES.md"+chr(96)).replace("memory/",chr(96)+"memory/"+chr(96))
    for name in ("AGENTS.md","CLAUDE.md","GEMINI.md","CODEBUDDY.md"):
        p=root/name
        if not p.exists() and name!="AGENTS.md":continue
        old=p.read_text(encoding="utf-8-sig") if p.exists() else ""
        replace(p,inject_entry(old,exact))
    for parent in ("skills",".agents/skills",".claude/skills",".codebuddy/skills",".gemini/skills"):
        for skill in ("memory-handoff","memory-consolidate"):
            p=root/parent/skill/"SKILL.md"
            if p.is_file():
                old=p.read_text(encoding="utf-8-sig")
                if re.search(r"(?m)^name:\s*"+re.escape(skill)+r"\s*$",old) and ("memory/current.md" in old or "memory/history/" in old):
                    replace(p,"---\nname: "+skill+"\ndescription: V1 兼容入口，使用 V2 项目记忆\n---\n\n读取 MEMORY_RULES.md，按 V2 规则操作，不写旧 memory/。\n")
    p=root/".gitignore"; old=p.read_text(encoding="utf-8-sig") if p.exists() else ""
    missing=[x for x in ("/.project-memory/memory.db*","/.project-memory/v1-backup/","/.project-memory/__pycache__/") if x not in old.splitlines()]
    if missing:replace(p,old.rstrip()+"\n\n# Project Memory local runtime\n"+"\n".join(missing)+"\n")
    launcher=root/"打开记忆页面.cmd"
    launchtext=r"""@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python ".project-memory\engine.py" ui
) else (
  py -3 ".project-memory\engine.py" ui
)
if errorlevel 1 pause
"""
    if not launcher.exists() or "build-memory-viewer.ps1" in launcher.read_text(encoding="utf-8-sig") or ".project-memory" in launcher.read_text(encoding="utf-8-sig"):
        replace(launcher,launchtext)
    return {"version":2,"migration":report,"legacy_sources":count,"selfcheck":verified,"notice":"原始 V1 记忆保留；请检验实际 Agent 自动入口"}
def manage(c,d):
    with transaction(c):
        r=c.execute("SELECT * FROM notes WHERE id=?",(d.get("id"),)).fetchone()
        if not r or d.get("expected_updated")!=r["updated"]:raise ValueError("记录不存在或已变化，请刷新")
        status=d.get("status",r["status"]); pinned=d.get("pinned",bool(r["pinned"]))
        content=clean(d.get("content",r["content"]),3000)
        if not content or status not in ("active","pending","archived") or not isinstance(pinned,bool):raise ValueError("非法记录")
        tier=d.get("tier",r["tier"])
        kind=clean(d.get("type",r["kind"]),48);topic=clean(d.get("topic",r["topic"]),120)
        if tier not in (1,2) or isinstance(tier,bool):raise ValueError("非法层级")
        if status=="active" and topic and c.execute("SELECT 1 FROM notes WHERE topic=? AND status='active' AND id<>?",(topic,r["id"])).fetchone():raise ValueError("同主题冲突")
        fp=digest(str(tier)+"\n"+kind+"\n"+topic+"\n"+" ".join(content.split()))
        c.execute("UPDATE notes SET tier=?,kind=?,topic=?,content=?,status=?,pinned=?,fingerprint=?,updated=? WHERE id=?",(tier,kind,topic,content,status,int(pinned),fp,now(),r["id"]))
    return {"id":r["id"],"status":status}
PAGE="""<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>项目记忆 V2</title><style>body{font:16px system-ui;max-width:850px;margin:24px auto;padding:0 16px;background:#fafafa}article{background:white;border:1px solid #ddd;padding:16px;margin:12px 0;border-radius:8px}textarea,input,select,button{font:inherit;padding:6px;margin:4px}textarea{width:95%;min-height:100px}pre{white-space:pre-wrap;overflow-wrap:anywhere}</style><h1>项目记忆 V2</h1><p>本机项目 · L0 工作台 / L1 核心 / L2 经验</p><pre id="work"></pre><input id="q" placeholder="搜索记忆"><select id="s"><option value="all">全部</option><option value="active">有效</option><option value="pending">待确认</option><option value="archived">归档</option></select><button id="go">查询</button><p id="msg"></p><main id="list"></main><script>
const token=TOKEN;const $=id=>document.getElementById(id);
async function api(path,body){const r=await fetch(path,{method:body?'POST':'GET',headers:{'X-PM-Token':token,'Content-Type':'application/json'},body:body?JSON.stringify(body):undefined});const j=await r.json();if(!r.ok)throw Error(j.error);return j}
async function load(){try{const d=await api('/data?q='+encodeURIComponent($('q').value)+'&status='+$('s').value);$('work').textContent=JSON.stringify(d.handoff,null,2);$('list').replaceChildren();for(const n of d.notes){const a=document.createElement('article'),m=document.createElement('small'),t=document.createElement('textarea'),s=document.createElement('select'),p=document.createElement('input'),l=document.createElement('label'),b=document.createElement('button');m.textContent='L'+n.tier+' · '+n.kind+' · '+n.source+' · #'+n.id;t.value=n.content;for(const x of ['active','pending','archived']){const o=document.createElement('option');o.value=x;o.textContent={active:'有效',pending:'待确认',archived:'归档'}[x];s.append(o)}s.value=n.status;p.type='checkbox';p.checked=!!n.pinned;l.append(p,'锁定');b.textContent='保存';b.onclick=async()=>{try{await api('/manage',{id:n.id,expected_updated:n.updated,content:t.value,status:s.value,pinned:p.checked});$('msg').textContent='已保存';await load()}catch(e){$('msg').textContent=e.message}};a.append(m,t,s,l,b);$('list').append(a)}}catch(e){$('msg').textContent=e.message}}$('go').onclick=load;load();
</script></html>"""
def ui(root):
    token=secrets.token_urlsafe(32)
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def reply(self,code,value,typ="application/json; charset=utf-8"):
            body=value if isinstance(value,bytes) else json.dumps(value,ensure_ascii=False).encode()
            self.send_response(code)
            for k,v in {"Content-Type":typ,"Content-Length":str(len(body)),"Cache-Control":"no-store","X-Content-Type-Options":"nosniff","X-Frame-Options":"DENY","Content-Security-Policy":"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; connect-src 'self'; frame-ancestors 'none'"}.items():self.send_header(k,v)
            self.end_headers();self.wfile.write(body)
        def host(self):return "127.0.0.1:"+str(self.server.server_port)
        def allowed(self,post=False):
            return self.headers.get("Host")==self.host() and (not post or self.headers.get("Origin")=="http://"+self.host()) and secrets.compare_digest(self.headers.get("X-PM-Token",""),token)
        def do_GET(self):
            u=urlsplit(self.path)
            if self.headers.get("Host")!=self.host():self.reply(403,{"error":"forbidden"});return
            if u.path=="/":self.reply(200,PAGE.replace("TOKEN",json.dumps(token),1).encode(),"text/html; charset=utf-8");return
            if u.path!="/data" or not self.allowed():self.reply(403,{"error":"forbidden"});return
            try:
                q=parse_qs(u.query); c=connect(root)
                try:self.reply(200,{"handoff":current(c)[1],"notes":search(c,q.get("q",[""])[0],50,q.get("status",["all"])[0])})
                finally:c.close()
            except Exception as e:self.reply(400,{"error":str(e)})
        def do_POST(self):
            if self.path!="/manage" or not self.allowed(True):self.reply(403,{"error":"forbidden"});return
            try:
                size=int(self.headers.get("Content-Length","0"))
                if not 0<size<=32000:raise ValueError("非法长度")
                d=json.loads(self.rfile.read(size));c=connect(root)
                try:self.reply(200,manage(c,d))
                finally:c.close()
            except Exception as e:self.reply(400,{"error":str(e)})
    server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
    url="http://127.0.0.1:"+str(server.server_port)
    print(url,flush=True);webbrowser.open(url)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
def main():
    if hasattr(sys.stdout,"reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8");sys.stderr.reconfigure(encoding="utf-8")
    p=argparse.ArgumentParser()
    p.add_argument("command",choices=["deploy","context","save","search","check","manage","ui","backup","review"])
    p.add_argument("--project",default=".");p.add_argument("--task",default="");p.add_argument("--query",default="");p.add_argument("--status",default="active");p.add_argument("--input",type=Path);p.add_argument("--output",type=Path)
    p.add_argument("--after",type=int,default=0)
    a=p.parse_args()
    try:
        if a.command=="deploy":r=deploy(Path(a.project).resolve())
        else:
            root=find_root(a.project)
            if a.command=="ui":ui(root);return 0
            c=connect(root)
            try:
                if a.command=="context":r=context(c,a.task)
                elif a.command=="search":r=search(c,a.query,status=a.status)
                elif a.command=="check":r=check(c)
                elif a.command=="review":
                    rows=[dict(x) for x in c.execute("SELECT id,tier,kind,topic,content,source,status,pinned,updated FROM notes WHERE source LIKE 'V1:%' AND id>? ORDER BY id LIMIT 15",(a.after,))]
                    r={"notes":rows,"next_after":rows[-1]["id"] if rows else None}
                elif a.command in ("save","manage"):
                    d=json.loads(a.input.read_text(encoding="utf-8-sig") if a.input else sys.stdin.buffer.read().decode("utf-8-sig"))
                    r=(save if a.command=="save" else manage)(c,d)
                elif a.command=="backup":
                    if not a.output or a.output.exists():raise ValueError("需要新备份路径")
                    dest=sqlite3.connect(a.output)
                    try:c.backup(dest)
                    finally:dest.close()
                    r={"backup":str(a.output)}
            finally:c.close()
        print(json.dumps(r,ensure_ascii=False,indent=2));return 0
    except Exception as e:
        print(json.dumps({"error":str(e)},ensure_ascii=False),file=sys.stderr);return 1
if __name__=="__main__":raise SystemExit(main())
