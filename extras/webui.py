# -*- coding: utf-8 -*-
"""DSH Super-agent 本地派单工具（Claude Code 风格 Web UI）。

后端：127.0.0.1:3083，提供 /api/overview、/api/dispatch、/api/config 与页面。
前端：仿 Claude 桌面版布局（左侧会话式工单列表、中间对话区、右侧背景任务面板）。
依赖：gh CLI（已登录）、本机 dsh-superagent 服务（127.0.0.1:3082）。
"""
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

ORCH = "http://127.0.0.1:3082/orchestrator/api"
HDR = {"x-orchestrator-request": "1"}
PORT = 3083
CONFIG_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "dsh-superagent-dispatch")
CONFIG_FILE = os.path.join(CONFIG_DIR, "config.json")
CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
DEFAULT_REPO = "owner/playground"
DEFAULT_AGENT = "owner"
URL_RE = re.compile(r"https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/(?:issues|pull)/\d+")


def load_config():
    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def save_config(cfg):
    try:
        os.makedirs(CONFIG_DIR, exist_ok=True)
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=1)
    except Exception:
        pass


def orch_get(path, timeout=5):
    req = urllib.request.Request(ORCH + path, headers=HDR)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def find_gh():
    exe = shutil.which("gh")
    if exe:
        return exe
    fallback = os.path.join(os.path.expanduser("~"), "gh-cli", "bin", "gh.exe")
    return fallback if os.path.exists(fallback) else "gh"


def create_issue(repo, title, body):
    proc = subprocess.run(
        [find_gh(), "issue", "create", "--repo", repo, "--title", title, "--body", body],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
        creationflags=CREATE_NO_WINDOW, timeout=90,
    )
    if proc.returncode != 0:
        detail = (proc.stderr or proc.stdout or "").strip()
        raise RuntimeError(detail[:500] or f"gh 退出码 {proc.returncode}")
    m = URL_RE.search(proc.stdout or "")
    return m.group(0) if m else (proc.stdout or "").strip()


def build_issue(text, agent):
    body = (text or "").strip()
    mention = "@" + agent
    lines = [ln.strip() for ln in body.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    if first.lower().startswith(mention.lower()):
        first = first[len(mention):].strip()
    if len(first) > 64:
        first = first[:63] + "…"
    if mention.lower() not in body.lower():
        body = f"{mention} {body}".strip()
    return first, body


def ticket_url(item):
    m = URL_RE.search(item.get("summary") or "")
    if m:
        return m.group(0)
    for thread in item.get("threads") or []:
        m = URL_RE.search(thread.get("url") or "")
        if m:
            return m.group(0)
    return None


def overview():
    agent = DEFAULT_AGENT
    service = {"runtime": None, "agent": agent, "running": 0, "queued": 0}
    try:
        state = orch_get("/state")
        agent = ((state.get("setup") or {}).get("accounts") or {}).get("agent") or agent
        runtime = ((state.get("health") or {}).get("runtime") or {}).get("state")
        load = state.get("load") or {}
        service = {"runtime": runtime, "agent": agent,
                   "running": load.get("running") or 0, "queued": load.get("queued") or 0}
    except Exception:
        pass
    tickets = []
    for params in ("/tickets?state=open&limit=50", "/tickets?state=ended&limit=10"):
        try:
            view = orch_get(params)
            tickets.extend(view.get("items") or [])
        except Exception:
            pass
    tickets.sort(key=lambda t: t.get("updatedAt") or "", reverse=True)
    rows = []
    for item in tickets:
        rows.append({
            "id": item.get("id"),
            "title": item.get("title") or "(无标题)",
            "stage": item.get("stage") or "open",
            "outcome": (item.get("ended") or {}).get("outcome"),
            "summary": (item.get("summary") or "").strip(),
            "createdAt": item.get("createdAt") or "",
            "updatedAt": item.get("updatedAt") or "",
            "url": ticket_url(item),
        })
    return {"service": service, "tickets": rows}


HTML = """<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Super Agent 派单</title>
<link rel="icon" type="image/x-icon" href="/favicon.ico">
<style>
:root{
  --bg:#f8f7f4; --side:#f2f0eb; --card:#ffffff; --line:#e8e4dc; --line2:#ddd8ce;
  --text:#26241f; --muted:#7b766c; --faint:#a9a397;
  --accent:#c25e3a; --accent-deep:#a8431f; --accent-soft:#f7e9e2;
  --blue:#4a7bd0; --green:#2e9e62; --amber:#c07a1e; --red:#c9453a;
  --radius:12px;
  --shadow-sm:0 1px 2px rgba(38,30,20,.05);
  --shadow-md:0 2px 6px rgba(38,30,20,.06),0 1px 2px rgba(38,30,20,.05);
  --shadow-lg:0 18px 44px -16px rgba(38,30,20,.22),0 2px 8px rgba(38,30,20,.06);
}
*{box-sizing:border-box}
html,body{margin:0;height:100%}
body{font-family:"Segoe UI Variable Text","Segoe UI","Microsoft YaHei UI",system-ui,sans-serif;color:var(--text);font-size:13.5px;overflow:hidden;
  background:radial-gradient(760px 400px at 12% -8%, rgba(194,94,58,.06), transparent 60%), var(--bg);
  -webkit-font-smoothing:antialiased;text-rendering:optimizeLegibility;
  animation:uiIn .28s ease both}
@keyframes uiIn{from{opacity:0}to{opacity:1}}
::selection{background:rgba(194,94,58,.18)}
button:focus-visible,input:focus-visible,textarea:focus-visible,a:focus-visible{outline:2px solid rgba(194,94,58,.45);outline-offset:2px}
::-webkit-scrollbar{width:9px;height:9px}
::-webkit-scrollbar-thumb{background:rgba(0,0,0,.14);border-radius:8px;border:2px solid transparent;background-clip:content-box}
::-webkit-scrollbar-thumb:hover{background:rgba(0,0,0,.24);border:2px solid transparent;background-clip:content-box}

.shell{display:flex;height:100vh}
.splitter{flex:none;width:9px;margin:0 -2px;cursor:col-resize;position:relative;z-index:6}
.splitter::after{content:"";position:absolute;left:4px;top:0;bottom:0;width:1px;background:transparent;transition:background .15s}
.splitter:hover::after{background:var(--line2)}
.splitter.dragging::after{background:var(--accent);width:2px;left:3.5px}
body.resizing{cursor:col-resize;user-select:none}
.layout-pop{position:fixed;right:16px;top:52px;z-index:60;width:292px;background:var(--card);border:1px solid var(--line2);border-radius:12px;box-shadow:0 14px 40px rgba(0,0,0,.16);padding:14px 16px 12px;display:none}
.layout-pop.open{display:block;animation:popIn .16s ease}
@keyframes popIn{from{opacity:0;transform:translateY(-4px) scale(.98)}to{opacity:1;transform:none}}
.lp-title{font-weight:600;font-size:12.8px;margin-bottom:10px}
.lp-row{display:flex;align-items:center;gap:10px;margin:10px 0;font-size:12.5px;color:var(--muted)}
.lp-row span{width:32px;flex:none}
.lp-row input[type=range]{flex:1;accent-color:var(--accent);height:18px;min-width:0}
.lp-row b{width:48px;text-align:right;color:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
.lp-actions{display:flex;justify-content:flex-end;margin-top:6px}
.lp-hint{color:var(--faint);font-size:11.5px;margin-top:8px;line-height:1.6}

/* ---------- 左侧栏 ---------- */
.sidebar{background:var(--side);border-right:1px solid var(--line);display:flex;flex-direction:column;min-height:0;width:var(--sidew,256px);min-width:200px;max-width:420px;flex:none}
.brand{display:flex;align-items:center;gap:10px;padding:16px 16px 10px}
.mark{width:28px;height:28px;border-radius:9px;background:linear-gradient(135deg,#e0925f,#c25e3a 60%,#a8431f);display:grid;place-items:center;color:#fff;font-weight:700;font-size:13px;box-shadow:0 4px 12px rgba(194,94,58,.28),inset 0 1px 0 rgba(255,255,255,.35)}
.mark svg{width:15px;height:15px}
.brand b{font-size:13.5px;letter-spacing:.2px}
.brand .ver{color:var(--faint);font-size:11px;margin-left:auto}
.newbtn{margin:4px 12px 10px;display:flex;align-items:center;gap:8px;padding:9px 12px;border-radius:10px;border:1px solid var(--line2);background:var(--card);color:var(--text);cursor:pointer;font:inherit;font-size:13px;transition:border-color .15s, box-shadow .15s, transform .12s}
.newbtn:hover{border-color:#c9c3b8;box-shadow:var(--shadow-md);transform:translateY(-1px)}
.newbtn svg{width:13px;height:13px}
.newbtn kbd{margin-left:auto;color:var(--faint);font-family:inherit;font-size:11px;border:1px solid var(--line2);border-radius:5px;padding:0 5px}
.side-scroll{flex:1;overflow-y:auto;padding:2px 8px 10px;min-height:0}
.group{color:var(--faint);font-size:11px;letter-spacing:.4px;margin:12px 8px 4px}
.session{position:relative;display:flex;align-items:center;gap:8px;padding:8px 9px;border-radius:9px;cursor:pointer;border:1px solid transparent;transition:background .13s, border-color .13s}
.session:hover{background:rgba(38,30,20,.05)}
.session.active{background:var(--card);border-color:var(--line2);box-shadow:var(--shadow-sm)}
.session.active::before{content:"";position:absolute;left:-1px;top:8px;bottom:8px;width:2.5px;border-radius:2px;background:var(--accent)}
.session .dot{flex:none;width:7px;height:7px;border-radius:50%;background:var(--faint)}
.session .dot.working{background:var(--blue);animation:pulse 1.8s ease-in-out infinite}
@keyframes pulse{0%,100%{opacity:.45}50%{opacity:1}}
.session .dot.working{background:var(--blue)}
.session .dot.person{background:var(--amber)}
.session .dot.ok{background:var(--green)}
.session .name{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;font-size:13px}
.session .time{flex:none;color:var(--faint);font-size:11px}
.side-foot{border-top:1px solid var(--line);padding:10px 16px;color:var(--faint);font-size:11.5px;display:flex;align-items:center;gap:7px}
.side-foot .dot{width:7px;height:7px;border-radius:50%;background:var(--faint)}
.side-foot .dot.on{background:var(--green)}
.side-foot .dot.warn{background:var(--amber)}
.side-foot .dot.off{background:var(--red)}

/* ---------- 中间 ---------- */
.main{display:flex;flex-direction:column;min-width:0;min-height:0;background:var(--bg);flex:1}
.main-head{display:flex;align-items:center;gap:10px;padding:10px 22px;border-bottom:1px solid var(--line);background:rgba(249,248,246,.9);backdrop-filter:blur(6px)}
.main-head .title{font-weight:600;font-size:13.8px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;flex:0 1 auto;min-width:0}
.main-head .pill,.main-head .ghost{flex:none;white-space:nowrap}
.main-head .spacer{flex:1}
.pill{font-size:11.5px;padding:3px 9px;border-radius:999px;border:1px solid var(--line2);color:var(--muted);background:var(--card);white-space:nowrap}
.pill.working{color:var(--blue);border-color:#cddbf3;background:#eef3fb}
.pill.person{color:var(--amber);border-color:#f0e0c4;background:#fbf3e6}
.pill.ok{color:var(--green);border-color:#cfe7db;background:#ecf6f0}
.ghost{border:1px solid var(--line2);background:var(--card);color:var(--muted);border-radius:8px;height:28px;padding:0 11px;font:inherit;font-size:12px;cursor:pointer;display:inline-flex;align-items:center;gap:6px;text-decoration:none;transition:border-color .15s,color .15s,box-shadow .15s,transform .12s}
.ghost:hover{border-color:#c9c3b8;color:var(--text);box-shadow:var(--shadow-sm);transform:translateY(-1px)}
.thread{flex:1;overflow-y:auto;padding:26px 26px 12px;min-height:0}
.thread-inner{max-width:760px;margin:0 auto;display:flex;flex-direction:column;gap:18px}
.welcome{text-align:center;color:var(--muted);padding:12vh 0 0}
.welcome .logo-big{width:54px;height:54px;border-radius:15px;background:linear-gradient(135deg,#e0925f,#c25e3a 60%,#a8431f);margin:0 auto 18px;display:grid;place-items:center;color:#fff;font-size:22px;font-weight:700;box-shadow:0 12px 28px -8px rgba(194,94,58,.45),inset 0 1px 0 rgba(255,255,255,.35)}
.welcome .logo-big svg{width:26px;height:26px}
.welcome h2{margin:0 0 8px;font-size:17px;color:var(--text);font-weight:600}
.welcome p{margin:4px 0;font-size:13px}
.welcome .tips{margin-top:22px;display:inline-flex;flex-direction:column;gap:6px;text-align:left;font-size:12.5px;color:var(--faint)}
.msg{display:flex;flex-direction:column;gap:6px}
.msg.right{align-items:flex-end}
.bubble{max-width:78%;padding:10px 14px;border-radius:16px;line-height:1.65;white-space:pre-wrap;word-break:break-word}
.msg.right .bubble{background:linear-gradient(180deg,#efeae2,#eae4db);border:1px solid #e2dbd0;border-bottom-right-radius:5px;box-shadow:var(--shadow-sm)}
.msg.left .bubble{background:var(--card);border:1px solid var(--line);border-bottom-left-radius:5px;box-shadow:var(--shadow-sm)}
.who{display:flex;align-items:center;gap:7px;font-size:12px;color:var(--faint)}
.who .mini{width:16px;height:16px;border-radius:5px;background:linear-gradient(135deg,#c25e3a,#e0a37f);display:grid;place-items:center;color:#fff;font-size:9px;font-weight:700}
.msg .time{font-size:11px;color:var(--faint)}
.agent-text{line-height:1.7;white-space:pre-wrap;word-break:break-word}
.agent-actions{display:flex;gap:8px;margin-top:4px}
.linkchip{display:inline-flex;align-items:center;gap:6px;font-size:12px;color:var(--accent);text-decoration:none;border:1px solid #ecd3c6;background:var(--accent-soft);padding:4px 10px;border-radius:8px;transition:transform .12s,box-shadow .15s}
.linkchip:hover{transform:translateY(-1px);box-shadow:0 4px 12px -4px rgba(194,94,58,.35)}

/* ---------- 输入区 ---------- */
.composer{padding:10px 22px 16px;background:linear-gradient(180deg,rgba(249,248,246,0),var(--bg) 30%)}
.composer-box{max-width:760px;margin:0 auto;background:var(--card);border:1px solid var(--line2);border-radius:16px;box-shadow:var(--shadow-md),0 14px 34px -18px rgba(38,30,20,.25);padding:12px 14px 10px;transition:border-color .15s, box-shadow .2s}
.composer-box:focus-within{border-color:#cdbfae;box-shadow:var(--shadow-md),0 0 0 3px rgba(194,94,58,.10),0 16px 40px -18px rgba(38,30,20,.28)}
.composer textarea{width:100%;border:none;outline:none;resize:none;font:inherit;font-size:13.5px;line-height:1.6;background:transparent;color:var(--text);min-height:46px;max-height:180px}
.composer textarea::placeholder{color:var(--faint)}
.composer-row{display:flex;align-items:center;gap:10px;margin-top:8px;flex-wrap:nowrap}
.repo-chip{display:flex;align-items:center;gap:6px;color:var(--faint);font-size:12px;border:1px solid var(--line);border-radius:8px;padding:4px 9px;background:#fbfaf8;flex:1;min-width:120px}
.repo-chip svg{width:12px;height:12px;flex:none}
.repo-chip input{border:none;outline:none;background:transparent;color:var(--muted);font:inherit;font-size:12px;width:100%;min-width:0}
.mention{margin-left:auto;font-size:12px;color:var(--faint);flex:none;white-space:nowrap}
.mention b{color:var(--accent);font-weight:600}
.send{border:none;border-radius:9px;background:var(--text);color:#fff;font:inherit;font-size:12.5px;font-weight:600;padding:8px 16px;cursor:pointer;display:inline-flex;align-items:center;gap:8px;transition:opacity .15s, transform .12s, box-shadow .15s;flex:none;white-space:nowrap}
.send:hover{opacity:.92;transform:translateY(-1px);box-shadow:0 8px 18px -8px rgba(38,30,20,.5)}
.send:active{transform:translateY(0) scale(.99)}
.send:active{transform:scale(.98)}
.send:disabled{opacity:.45;cursor:default}
.spin{width:12px;height:12px;border-radius:50%;border:2px solid rgba(255,255,255,.4);border-top-color:#fff;animation:spin .7s linear infinite}
@keyframes spin{to{transform:rotate(360deg)}}
.result{max-width:760px;margin:6px auto 0;font-size:12.5px;color:var(--muted);min-height:16px;padding:0 4px}
.result a{color:var(--accent)}
.result.error{color:var(--red)}
.kbd-hint{max-width:760px;margin:6px auto 0;color:var(--faint);font-size:11.5px;display:flex;gap:14px;padding:0 4px;align-items:center}
.kbd-hint kbd{font-family:inherit;font-size:10.5px;color:var(--muted);background:var(--card);border:1px solid var(--line2);border-bottom-width:2px;border-radius:5px;padding:1px 5px;margin-right:4px}

/* ---------- 右侧栏 ---------- */
.right{background:var(--side);border-left:1px solid var(--line);display:flex;flex-direction:column;min-height:0;width:var(--rightw,252px);min-width:200px;max-width:460px;flex:none}
.right-scroll{flex:1;overflow-y:auto;padding:14px 14px 20px;min-height:0}
.panel-title{display:flex;align-items:center;gap:8px;color:var(--text);font-weight:600;font-size:12.8px;margin:6px 2px 10px}
.panel-title .count{color:var(--faint);font-weight:400;font-size:11.5px;margin-left:auto}
.task-card{position:relative;background:var(--card);border:1px solid var(--line);border-radius:10px;padding:10px 11px 10px 13px;margin-bottom:8px;cursor:pointer;transition:border-color .15s, box-shadow .15s, transform .12s}
.task-card::before{content:"";position:absolute;left:0;top:10px;bottom:10px;width:2.5px;border-radius:2px;background:transparent;transition:background .15s}
.task-card.working::before{background:var(--blue)}
.task-card.person::before{background:var(--amber)}
.task-card:hover{border-color:#cfc9bd;box-shadow:var(--shadow-md);transform:translateY(-1px)}
.task-card .t1{display:flex;align-items:center;gap:7px;font-size:12.5px;font-weight:550;overflow:hidden}
.task-card .t1 span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.task-card .t2{color:var(--faint);font-size:11.5px;margin-top:4px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.dot-s{width:6px;height:6px;border-radius:50%;background:var(--faint);flex:none}
.dot-s.working{background:var(--blue)}
.dot-s.person{background:var(--amber)}
.dot-s.ok{background:var(--green)}
.stats{background:var(--card);border:1px solid var(--line);border-radius:10px;padding:4px 11px;margin-bottom:14px}
.stat{display:flex;justify-content:space-between;padding:7px 0;border-bottom:1px solid var(--line);font-size:12.5px;color:var(--muted)}
.stat:last-child{border-bottom:none}
.stat b{color:var(--text);font-weight:600;font-variant-numeric:tabular-nums}
.stat b.ok{color:var(--green)}
.stat b.warn{color:var(--amber)}
.stat b.off{color:var(--red)}
.hintbox{color:var(--faint);font-size:11.8px;line-height:1.7;padding:0 2px}
.hintbox code{background:rgba(0,0,0,.05);border-radius:4px;padding:0 4px;font-family:ui-monospace,Consolas,monospace;font-size:11px}
@media (max-width:960px){.right,.splitter.r{display:none}.sidebar{width:236px!important}}
@media (prefers-reduced-motion:reduce){*{animation:none!important;transition:none!important}}
</style>
</head>
<body>
<div class="shell">
  <aside class="sidebar">
    <div class="brand"><div class="mark"><svg viewBox="0 0 24 24"><path d="M13 2 4.5 13.5H11L9.8 22l8.7-11.5H12L13 2Z" fill="#fff"/></svg></div><b>Super Agent</b><span class="ver">派单</span></div>
    <button class="newbtn" id="newBtn">
      <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 5v14M5 12h14"/></svg>
      新任务<kbd>/</kbd>
    </button>
    <div class="side-scroll">
      <div class="group" id="gOpen">进行中</div>
      <div id="openList"></div>
      <div class="group" id="gEnded">已结束</div>
      <div id="endedList"></div>
    </div>
    <div class="side-foot"><span class="dot" id="footDot"></span><span id="footText">正在连接服务…</span></div>
  </aside>

  <div class="splitter" id="splitL" title="拖动调整左栏宽度，双击恢复默认"></div>

  <main class="main">
    <div class="main-head">
      <div class="title" id="headTitle">新任务</div>
      <span class="pill" id="headPill" style="display:none"></span>
      <div class="spacer"></div>
      <a class="ghost" id="headLink" style="display:none" target="_blank" rel="noopener">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M18 13v6a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V8a2 2 0 0 1 2-2h6M15 3h6v6M10 14 21 3"/></svg>
        打开 Issue / PR
      </a>
      <button class="ghost" id="layoutBtn" title="调整栏宽">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 4v16M20 4v16M9 4v16M15 4v16" opacity=".9"/></svg>
        布局
      </button>
      <button class="ghost" id="refreshBtn" title="刷新">
        <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M21 12a9 9 0 1 1-2.64-6.36M21 3v6h-6"/></svg>
        刷新
      </button>
    </div>

    <div class="thread" id="thread">
      <div class="thread-inner" id="threadInner">
        <div class="welcome" id="welcome">
          <div class="logo-big"><svg viewBox="0 0 24 24"><path d="M13 2 4.5 13.5H11L9.8 22l8.7-11.5H12L13 2Z" fill="#fff"/></svg></div>
          <h2>写一个任务，剩下的交给 Super Agent</h2>
          <p>它会认领请求、独立开工、提交 Pull Request，并在 Issue 里回复你。</p>
          <div class="tips">
            <span>· 一个任务一件事，写清目标与验收标准</span>
            <span>· 完成后到「进行中」查看进展，点开可看 PR</span>
            <span>· 输入框里按 Enter 直接派发</span>
          </div>
        </div>
      </div>
    </div>

    <div class="composer">
      <div class="composer-box">
        <textarea id="task" placeholder="描述要做什么……"></textarea>
        <div class="composer-row">
          <span class="repo-chip">
            <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><path d="M6 3v12m0 0a3 3 0 1 0 0 6 3 3 0 0 0 0-6Zm12-9a3 3 0 1 1 0-6 3 3 0 0 1 0 6Zm0 0v3a4 4 0 0 1-4 4H6"/></svg>
            <input id="repo" spellcheck="false">
          </span>
          <span class="mention">提及 <b>@<span id="agent">…</span></b></span>
          <button class="send" id="sendBtn"><span id="sendLabel">派发</span>
            <svg width="13" height="13" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4"><path d="M5 12h13M13 6l6 6-6 6"/></svg>
          </button>
        </div>
      </div>
      <div class="result" id="result"></div>
      <div class="kbd-hint"><span><kbd>Enter</kbd>发送</span><span><kbd>Shift + Enter</kbd>换行</span><span>每 4 秒自动刷新</span></div>
    </div>
  </main>

  <div class="splitter r" id="splitR" title="拖动调整右栏宽度，双击恢复默认"></div>

  <aside class="right">
    <div class="right-scroll">
      <div class="panel-title">背景任务<span class="count" id="taskCount"></span></div>
      <div id="taskCards"></div>
      <div class="panel-title">系统状态</div>
      <div class="stats">
        <div class="stat"><span>服务</span><b id="svcState">…</b></div>
        <div class="stat"><span>执行中 / 排队</span><b id="load">0 / 0</b></div>
        <div class="stat"><span>智能体</span><b id="agentStat">…</b></div>
      </div>
      <div class="panel-title">提示</div>
      <div class="hintbox">
        每个任务对应一个 GitHub Issue；Agent 完成修改后会开 PR 并在 Issue 里回复。<br><br>
        受单账号限制，跟进请新开任务，不要在 Issue 里评论。<br><br>
        服务离线时：到终端标签运行 <code>dsh-superagent-start.cmd</code>。
      </div>
    </div>
  </aside>
</div>

<div class="layout-pop" id="layoutPop">
  <div class="lp-title">栏宽调整</div>
  <div class="lp-row"><span>左栏</span><input type="range" id="sideRange" min="200" max="420" step="1"><b id="sideVal">256px</b></div>
  <div class="lp-row"><span>右栏</span><input type="range" id="rightRange" min="200" max="460" step="1"><b id="rightVal">252px</b></div>
  <div class="lp-actions"><button class="ghost" id="resetLayout">恢复默认</button></div>
  <div class="lp-hint">也可以直接拖动两栏之间的分隔条；双击分隔条恢复默认。窗口过窄时右栏会自动隐藏。</div>
</div>

<script>
const $ = id => document.getElementById(id);
let agent = "owner";
let busy = false;
let data = {service:{}, tickets:[]};
let selected = null;

const STAGE_PILL = {
  working: ["working", "执行中"],
  person: ["person", "待人处理"],
  idle: ["", "待触发"],
  open: ["", "处理中"],
};
const MINI = '<span class="mini"><svg viewBox="0 0 24 24" width="9" height="9" fill="#fff"><path d="M13 2 4.5 13.5H11L9.8 22l8.7-11.5H12L13 2Z"/></svg></span>';
const BIGLOGO = '<div class="logo-big"><svg viewBox="0 0 24 24"><path d="M13 2 4.5 13.5H11L9.8 22l8.7-11.5H12L13 2Z" fill="#fff"/></svg></div>';

function esc(s){return String(s ?? "").replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));}
function hhmm(iso){return (iso || "").slice(11,16);}

function stageInfo(t){
  if (t.stage === "ended") {
    const ok = ["merged","completed"].includes(t.outcome);
    const label = {merged:"已合并", completed:"已完成", dropped:"已忽略", closed:"已关闭"}[t.outcome] || "已结束";
    return {cls: ok ? "ok" : "", label};
  }
  const [cls, label] = STAGE_PILL[t.stage] || ["", t.stage];
  return {cls, label};
}

function renderSidebar(){
  const open = data.tickets.filter(t => t.stage !== "ended");
  const ended = data.tickets.filter(t => t.stage === "ended");
  $("gOpen").style.display = open.length ? "" : "none";
  $("openList").innerHTML = open.map(sessionRow).join("");
  $("gEnded").style.display = ended.length ? "" : "none";
  $("endedList").innerHTML = ended.map(sessionRow).join("");
  for (const el of document.querySelectorAll(".session")) {
    el.addEventListener("click", () => { selected = el.dataset.id; renderThread(); renderSidebar(); });
  }
}

function sessionRow(t){
  const info = stageInfo(t);
  const active = selected === t.id ? " active" : "";
  return `<div class="session${active}" data-id="${esc(t.id)}">
    <span class="dot ${info.cls}"></span>
    <span class="name">${esc(t.title)}</span>
    <span class="time">${hhmm(t.updatedAt)}</span>
  </div>`;
}

function renderRight(){
  const open = data.tickets.filter(t => t.stage !== "ended");
  $("taskCount").textContent = open.length ? open.length + " 个" : "";
  $("taskCards").innerHTML = open.length ? open.map(t => {
    const info = stageInfo(t);
    const sum = t.summary ? esc(t.summary.slice(0, 90)) : "等待 Agent 响应…";
    return `<div class="task-card ${info.cls}" data-id="${esc(t.id)}">
      <div class="t1"><span class="dot-s ${info.cls}"></span><span>${esc(t.title)}</span></div>
      <div class="t2">${sum}</div>
    </div>`;
  }).join("") : `<div class="hintbox" style="margin-bottom:12px">没有进行中的任务。</div>`;
  for (const el of document.querySelectorAll(".task-card")) {
    el.addEventListener("click", () => { selected = el.dataset.id; renderThread(); renderSidebar(); });
  }
}

function renderStatus(){
  const svc = data.service || {};
  const runtime = svc.runtime;
  const footDot = $("footDot"), footText = $("footText");
  footDot.className = "dot";
  if (runtime === "ready") { footDot.classList.add("on"); footText.textContent = "服务在线"; }
  else if (runtime === "paused" || runtime === "starting") { footDot.classList.add("warn"); footText.textContent = runtime === "paused" ? "服务已暂停" : "服务启动中…"; }
  else { footDot.classList.add("off"); footText.textContent = "服务离线"; }
  const svcEl = $("svcState");
  svcEl.className = runtime === "ready" ? "ok" : (runtime ? "warn" : "off");
  svcEl.textContent = runtime === "ready" ? "在线" : (runtime === "paused" ? "暂停" : runtime === "starting" ? "启动中" : "离线");
  $("load").textContent = `${svc.running || 0} / ${svc.queued || 0}`;
  if (svc.agent) { agent = svc.agent; $("agent").textContent = agent; $("agentStat").textContent = "@" + agent; }
}

function renderThread(){
  const inner = $("threadInner");
  const ticket = data.tickets.find(t => t.id === selected);
  if (!ticket) {
    inner.innerHTML = document.getElementById("welcomeTemplate")?.innerHTML || "";
    if (!inner.innerHTML) {
      inner.innerHTML = `<div class="welcome">${BIGLOGO}
        <h2>写一个任务，剩下的交给 Super Agent</h2>
        <p>它会认领请求、独立开工、提交 Pull Request，并在 Issue 里回复你。</p>
        <div class="tips"><span>· 一个任务一件事，写清目标与验收标准</span><span>· 完成后到「进行中」查看进展，点开可看 PR</span><span>· 输入框里按 Enter 直接派发</span></div></div>`;
    }
    $("headTitle").textContent = "新任务";
    $("headPill").style.display = "none";
    $("headLink").style.display = "none";
    return;
  }
  const info = stageInfo(ticket);
  $("headTitle").textContent = ticket.title;
  const pill = $("headPill");
  pill.style.display = "";
  pill.className = "pill " + info.cls;
  pill.textContent = info.label;
  const link = $("headLink");
  if (ticket.url) { link.style.display = ""; link.href = ticket.url; } else link.style.display = "none";

  const summary = ticket.summary
    ? `<div class="bubble"><div class="agent-text">${esc(ticket.summary)}</div></div>`
    : `<div class="bubble"><div class="agent-text" style="color:var(--faint)">${ticket.stage === "ended" ? "该工单已结束。" : "等待 Agent 响应…（约 1 分钟内接单）"}</div></div>`;
  const linkChip = ticket.url ? `<div class="agent-actions"><a class="linkchip" href="${esc(ticket.url)}" target="_blank" rel="noopener">查看 ${ticket.url.includes("/pull/") ? "PR" : "Issue"} ↗</a></div>` : "";
  inner.innerHTML = `
    <div class="msg right">
      <div class="bubble">${esc(ticket.title)}</div>
      <div class="time">${hhmm(ticket.createdAt || ticket.updatedAt)} 派发</div>
    </div>
    <div class="msg left">
      <div class="who">${MINI}Super Agent <span class="pill ${info.cls}" style="font-size:10.5px;padding:1px 7px">${info.label}</span><span class="time">${hhmm(ticket.updatedAt)}</span></div>
      ${summary}
      ${linkChip}
    </div>`;
  const thread = $("thread");
  thread.scrollTop = thread.scrollHeight;
}

async function load(manual){
  try {
    const res = await fetch("/api/overview", {cache: "no-store"});
    data = await res.json();
  } catch (e) {
    data = {service: {runtime: null}, tickets: []};
  }
  renderStatus();
  renderSidebar();
  renderRight();
  renderThread();
}

async function dispatch(){
  if (busy) return;
  const text = $("task").value.trim();
  const repo = $("repo").value.trim();
  const result = $("result");
  if (!text || text.length < 4) {
    result.className = "result error";
    result.textContent = "请先填写任务描述。";
    $("task").focus();
    return;
  }
  busy = true;
  const btn = $("sendBtn");
  btn.disabled = true;
  $("sendLabel").textContent = "派发中";
  const spinner = document.createElement("div");
  spinner.className = "spin";
  btn.prepend(spinner);
  result.className = "result";
  result.textContent = "正在创建 Issue…";
  try {
    const res = await fetch("/api/dispatch", {method: "POST", headers: {"content-type": "application/json"},
      body: JSON.stringify({repo, text})});
    const out = await res.json();
    if (out.error) {
      result.className = "result error";
      result.textContent = "派发失败：" + out.error;
    } else {
      result.className = "result";
      result.innerHTML = `已派发 → <a href="${esc(out.url)}" target="_blank" rel="noopener">${esc(out.url)}</a>（约 1 分钟内出现工单）`;
      $("task").value = "";
      setTimeout(() => load(false), 2500);
      setTimeout(() => load(false), 20000);
    }
  } catch (e) {
    result.className = "result error";
    result.textContent = "派发失败：无法连接本地服务";
  } finally {
    busy = false;
    btn.disabled = false;
    $("sendLabel").textContent = "派发";
    spinner.remove();
  }
}

const LAYOUT = { side: 256, right: 252, MIN: 200, MAIN_MIN: 380, GAP: 18 };

function clampLayout(){
  const total = document.querySelector('.shell').clientWidth;
  if (!total) return;
  if (total > 960) {
    const maxSide = Math.max(LAYOUT.MIN, Math.min(420, total - LAYOUT.right - LAYOUT.MAIN_MIN - LAYOUT.GAP));
    const maxRight = Math.max(LAYOUT.MIN, Math.min(460, total - LAYOUT.side - LAYOUT.MAIN_MIN - LAYOUT.GAP));
    LAYOUT.side = Math.min(Math.max(LAYOUT.side, LAYOUT.MIN), maxSide);
    LAYOUT.right = Math.min(Math.max(LAYOUT.right, LAYOUT.MIN), maxRight);
  } else {
    LAYOUT.side = Math.min(Math.max(LAYOUT.side, LAYOUT.MIN), 420);
  }
}

function applyLayout(){
  const root = document.documentElement;
  root.style.setProperty('--sidew', LAYOUT.side + 'px');
  root.style.setProperty('--rightw', LAYOUT.right + 'px');
  $('sideRange').value = LAYOUT.side;
  $('sideVal').textContent = LAYOUT.side + 'px';
  $('rightRange').value = LAYOUT.right;
  $('rightVal').textContent = LAYOUT.right + 'px';
}

function saveLayout(){
  localStorage.setItem('dsh.layout', JSON.stringify({side: LAYOUT.side, right: LAYOUT.right}));
}

function resetLayout(){
  LAYOUT.side = 256; LAYOUT.right = 252;
  clampLayout(); applyLayout(); saveLayout();
}

function initLayout(){
  try {
    const saved = JSON.parse(localStorage.getItem('dsh.layout') || '{}');
    if (saved.side) LAYOUT.side = +saved.side;
    if (saved.right) LAYOUT.right = +saved.right;
  } catch (e) {}
  const bind = (el, dir, key) => {
    el.addEventListener('pointerdown', e => {
      e.preventDefault();
      el.setPointerCapture(e.pointerId);
      el.classList.add('dragging');
      document.body.classList.add('resizing');
      const startX = e.clientX, startW = LAYOUT[key];
      const move = ev => {
        LAYOUT[key] = Math.round(startW + dir * (ev.clientX - startX));
        clampLayout(); applyLayout();
      };
      const up = () => {
        el.removeEventListener('pointermove', move);
        el.removeEventListener('pointerup', up);
        el.classList.remove('dragging');
        document.body.classList.remove('resizing');
        saveLayout();
      };
      el.addEventListener('pointermove', move);
      el.addEventListener('pointerup', up);
    });
    el.addEventListener('dblclick', resetLayout);
  };
  bind($('splitL'), 1, 'side');
  bind($('splitR'), -1, 'right');
  $('sideRange').addEventListener('input', e => { LAYOUT.side = +e.target.value; clampLayout(); applyLayout(); });
  $('rightRange').addEventListener('input', e => { LAYOUT.right = +e.target.value; clampLayout(); applyLayout(); });
  $('sideRange').addEventListener('change', saveLayout);
  $('rightRange').addEventListener('change', saveLayout);
  $('resetLayout').addEventListener('click', resetLayout);
  $('layoutBtn').addEventListener('click', e => { e.stopPropagation(); $('layoutPop').classList.toggle('open'); });
  document.addEventListener('click', e => {
    const pop = $('layoutPop');
    if (pop.classList.contains('open') && !pop.contains(e.target)) pop.classList.remove('open');
  });
  new ResizeObserver(() => { clampLayout(); applyLayout(); }).observe(document.querySelector('.shell'));
  clampLayout(); applyLayout();
}

async function init(){
  const cfg = await fetch("/api/config").then(r => r.json()).catch(() => ({}));
  $("repo").value = cfg.repo || "owner/playground";
  if (cfg.agent) { agent = cfg.agent; $("agent").textContent = agent; }
  $("sendBtn").addEventListener("click", dispatch);
  $("refreshBtn").addEventListener("click", () => load(true));
  $("newBtn").addEventListener("click", () => { selected = null; renderThread(); renderSidebar(); $("task").focus(); });
  $("task").addEventListener("keydown", e => {
    if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); dispatch(); }
  });
  document.addEventListener("keydown", e => {
    if (e.key === "/" && document.activeElement.tagName !== "TEXTAREA" && document.activeElement.tagName !== "INPUT") {
      e.preventDefault(); $("task").focus();
    }
  });
  $("repo").addEventListener("change", () => {
    fetch("/api/config", {method: "POST", headers: {"content-type": "application/json"},
      body: JSON.stringify({repo: $("repo").value.trim()})}).catch(() => {});
  });
  initLayout();
  load(false);
  setInterval(() => load(false), 4000);
}
init();
</script>
</body>
</html>
"""


class Handler(BaseHTTPRequestHandler):
    server_version = "dsh-dispatch/2.1"

    def _host_ok(self):
        host = (self.headers.get("Host") or "").split(":")[0]
        return host in ("127.0.0.1", "localhost")

    def _send(self, code, body, ctype="application/json; charset=utf-8"):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, fmt, *args):
        pass

    def do_GET(self):
        if not self._host_ok():
            return self._send(403, '{"error":"forbidden"}')
        if self.path in ("/", "/index.html"):
            return self._send(200, HTML, "text/html; charset=utf-8")
        if self.path == "/api/overview":
            return self._send(200, json.dumps(overview(), ensure_ascii=False))
        if self.path == "/api/config":
            cfg = load_config()
            cfg.setdefault("repo", DEFAULT_REPO)
            cfg.setdefault("agent", DEFAULT_AGENT)
            return self._send(200, json.dumps(cfg, ensure_ascii=False))
        if self.path == "/favicon.ico":
            try:
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "app.ico"), "rb") as f:
                    return self._send(200, f.read(), "image/x-icon")
            except OSError:
                return self._send(204, b"")
        return self._send(404, '{"error":"not found"}')

    def do_POST(self):
        if not self._host_ok():
            return self._send(403, '{"error":"forbidden"}')
        try:
            length = int(self.headers.get("Content-Length") or 0)
            if length <= 0 or length > 32768:
                raise ValueError("bad length")
            payload = json.loads(self.rfile.read(length).decode("utf-8"))
        except Exception:
            return self._send(400, '{"error":"请求格式无效"}')
        if self.path == "/api/dispatch":
            text = (payload.get("text") or "").strip()
            repo = (payload.get("repo") or "").strip() or load_config().get("repo") or DEFAULT_REPO
            if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
                return self._send(400, json.dumps({"error": "仓库应写作 owner/name"}, ensure_ascii=False))
            agent = load_config().get("agent") or DEFAULT_AGENT
            title, body = build_issue(text, agent)
            if not title or len(body.replace("@" + agent, "").strip()) < 4:
                return self._send(400, json.dumps({"error": "任务描述太短"}, ensure_ascii=False))
            try:
                url = create_issue(repo, title, body)
            except Exception as error:
                return self._send(502, json.dumps({"error": str(error)}, ensure_ascii=False))
            cfg = load_config()
            cfg.update({"repo": repo, "agent": agent})
            save_config(cfg)
            return self._send(200, json.dumps({"url": url}, ensure_ascii=False))
        if self.path == "/api/config":
            cfg = load_config()
            if payload.get("repo"):
                cfg["repo"] = str(payload["repo"]).strip()
            save_config(cfg)
            return self._send(200, json.dumps(cfg, ensure_ascii=False))
        return self._send(404, '{"error":"not found"}')


def selftest():
    ok = True
    try:
        data = overview()
        print("service runtime:", data["service"]["runtime"])
        print("agent:", data["service"]["agent"])
        print("tickets:", len(data["tickets"]))
    except Exception as error:
        ok = False
        print("service check FAILED:", error)
    print("gh:", find_gh())
    title, body = build_issue("给 README 加一行说明", DEFAULT_AGENT)
    print("title:", title)
    print("body:", body)
    print("html bytes:", len(HTML.encode("utf-8")))
    return 0 if ok else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    try:
        server = ThreadingHTTPServer(("127.0.0.1", PORT), Handler)
    except OSError:
        print("port busy; another instance is running")
        return
    print(f"dsh-dispatch listening on http://127.0.0.1:{PORT}/")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
