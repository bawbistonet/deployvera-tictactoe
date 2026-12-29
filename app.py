#!/usr/bin/env python3
"""Tic-tac-toe web mini-game + live container measured-config page.

Python standard library only. Listens on 0.0.0.0:$PORT.
Routes:
  /          tic-tac-toe game (you are X, computer is O)
  /config    container measured configuration (human readable)
  /api/config  same measurements as JSON
  /healthz   JSON {"ok": true}
Only metrics are shown on the config page -- no environment variables,
credentials, or private addresses.
"""

import html
import json
import os
import platform
import socket
import time
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

START_TIME = time.time()


def _read_first_line(path):
    try:
        with open(path, encoding="utf-8", errors="ignore") as fh:
            return fh.readline().strip()
    except OSError:
        return None


def cpu_model():
    # /proc/cpuinfo: first "model name" line
    try:
        with open("/proc/cpuinfo", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                if line.lower().startswith("model name"):
                    return line.split(":", 1)[-1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine() or "unknown"


def meminfo():
    info = {}
    try:
        with open("/proc/meminfo", encoding="utf-8", errors="ignore") as fh:
            for line in fh:
                parts = line.split(":")
                if len(parts) == 2:
                    vals = parts[1].split()
                    if vals:
                        try:
                            info[parts[0].strip()] = int(vals[0])  # kB
                        except ValueError:
                            pass
    except OSError:
        pass
    return info


def fmt_mb(kb):
    if kb is None:
        return "unknown"
    return f"{kb / 1024:.1f} MB"


def disk_info(path="/"):
    try:
        st = os.statvfs(path)
        total = st.f_blocks * st.f_frsize
        free = st.f_bavail * st.f_frsize
        return {
            "total": f"{total / (1024 ** 3):.2f} GB",
            "used": f"{(total - free) / (1024 ** 3):.2f} GB",
            "free": f"{free / (1024 ** 3):.2f} GB",
        }
    except OSError:
        return {"total": "unknown", "used": "unknown", "free": "unknown"}


def egress_ip():
    # Best-effort public egress check, short timeout; never raise.
    for url in ("https://api.ipify.org", "https://checkip.amazonaws.com"):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "deployvera-config-check/1.0"})
            with urllib.request.urlopen(req, timeout=3) as resp:
                value = resp.read().decode("utf-8", "ignore").strip()
            # basic sanity: looks like an IP literal
            socket.inet_aton(value) if ":" not in value else socket.inet_pton(socket.AF_INET6, value)
            return value
        except Exception:
            continue
    return "unknown (egress check failed)"


def measured_config():
    mem = meminfo()
    try:
        load1, load5, load15 = os.getloadavg()
        load = f"{load1:.2f} / {load5:.2f} / {load15:.2f} (1/5/15 min)"
    except (OSError, AttributeError):
        load = "unknown"
    uptime_raw = _read_first_line("/proc/uptime")
    if uptime_raw:
        try:
            secs = float(uptime_raw.split()[0])
            uptime = f"{secs/3600:.2f} h ({int(secs)} s, container /proc/uptime)"
        except (ValueError, IndexError):
            uptime = "unknown"
    else:
        uptime = "unknown"
    return {
        "cpu_model": cpu_model(),
        "cpu_count_logical": os.cpu_count() or "unknown",
        "load_average": load,
        "memory_total": fmt_mb(mem.get("MemTotal")),
        "memory_available": fmt_mb(mem.get("MemAvailable")),
        "memory_free": fmt_mb(mem.get("MemFree")),
        "disk_root": disk_info("/"),
        "os": f"{platform.system()} {platform.release()} ({platform.machine()})",
        "python_version": platform.python_version(),
        "hostname": socket.gethostname(),
        "container_uptime": uptime,
        "process_uptime_seconds": round(time.time() - START_TIME, 1),
        "egress_public_ip": egress_ip(),
        "port_listening": os.environ.get("PORT", "8000"),
        "measured_at_unix": int(time.time()),
    }


GAME_PAGE = """&lt;!doctype html&gt;
&lt;html lang="zh-CN"&gt;
&lt;head&gt;
&lt;meta charset="utf-8"&gt;
&lt;meta name="viewport" content="width=device-width, initial-scale=1"&gt;
&lt;title&gt;井字棋小游戏&lt;/title&gt;
&lt;style&gt;
body{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#0f172a;color:#e2e8f0}
main{text-align:center;padding:24px}
h1{margin:0 0 6px;font-size:28px}
p.sub{color:#94a3b8;margin:0 0 18px}
#board{display:grid;grid-template-columns:repeat(3,88px);gap:10px;justify-content:center;margin:16px auto}
.cell{width:88px;height:88px;font-size:40px;font-weight:700;border-radius:14px;border:1px solid #334155;background:#1e293b;color:#e2e8f0;cursor:pointer}
.cell:hover{background:#273449}
.cell:disabled{cursor:default;opacity:.95}
#status{min-height:24px;font-size:17px;margin:10px 0 14px}
button.act{padding:10px 20px;border-radius:10px;border:0;background:#38bdf8;color:#082f49;font-weight:700;cursor:pointer;margin-right:8px}
a{color:#38bdf8}
.score{color:#94a3b8;font-size:14px;margin-top:12px}
&lt;/style&gt;
&lt;/head&gt;
&lt;body&gt;
&lt;main&gt;
&lt;h1&gt;井字棋&lt;/h1&gt;
&lt;p class="sub"&gt;你执 X，电脑执 O，先连成一线者胜。&lt;/p&gt;
&lt;div id="board"&gt;&lt;/div&gt;
&lt;div id="status"&gt;轮到你落子（X）&lt;/div&gt;
&lt;button class="act" id="restart"&gt;重新开始&lt;/button&gt;
&lt;a href="/config"&gt;看容器实测配置页 →&lt;/a&gt;
&lt;div class="score" id="score"&gt;&lt;/div&gt;
&lt;/main&gt;
&lt;script&gt;
const lines=[[0,1,2],[3,4,5],[6,7,8],[0,3,6],[1,4,7],[2,5,8],[0,4,8],[2,4,6]];
let board, over, score={x:0,o:0,d:0};
const boardEl=document.getElementById('board'), statusEl=document.getElementById('status'), scoreEl=document.getElementById('score');
function winner(b){for(const L of lines){const [a,c,d]=L; if(b[a]&amp;&amp;b[a]===b[c]&amp;&amp;b[a]===b[d]) return b[a];} return b.every(v=&gt;v)?'D':null;}
function bestMove(b){ // minimax for O, with occasional mistake so beginners can win
  function scorePos(bb,turn){const w=winner(bb); if(w==='O')return 10; if(w==='X')return -10; if(w==='D')return 0;
    let vals=[]; for(let i=0;i&lt;9;i++){if(!bb[i]){bb[i]=turn; vals.push(scorePos(bb,turn==='O'?'X':'O')); bb[i]='';}}
    return turn==='O'?Math.max(...vals):Math.min(...vals);}
  let best=-Infinity, moves=[];
  for(let i=0;i&lt;9;i++){if(!b[i]){b[i]='O'; const v=scorePos(b,'X'); b[i]=''; if(v&gt;best){best=v;moves=[i];} else if(v===best)moves.push(i);}}
  if(Math.random()&lt;0.35 &amp;&amp; moves.length&gt;1) return moves[Math.floor(Math.random()*moves.length)];
  // 35% of the time pick a random legal move instead (mate moves still found half the time via moves)
  const legal=moves.length?moves:b.map((v,i)=&gt;v?'':i).filter(v=&gt;v!=='');
  return legal[Math.floor(Math.random()*legal.length)];
}
function render(){
  boardEl.innerHTML='';
  board.forEach((v,i)=&gt;{const btn=document.createElement('button');btn.className='cell';btn.textContent=v;
    btn.disabled=!!v||over; btn.onclick=()=&gt;play(i); boardEl.appendChild(btn);});
  scoreEl.textContent=`胜 X：${score.x} · 胜 O：${score.o} · 平局：${score.d}`;
}
function play(i){
  if(board[i]||over)return;
  board[i]='X';
  let w=winner(board);
  if(!w){
    const m=bestMove(board.slice()); if(m!==undefined) board[m]='O';
    w=winner(board);
  }
  if(w){over=true;
    if(w==='X'){statusEl.textContent='你赢了！🎉';score.x++;}
    else if(w==='O'){statusEl.textContent='电脑赢了，再来一局。';score.o++;}
    else{statusEl.textContent='平局。';score.d++;}
  } else statusEl.textContent='轮到你落子（X）';
  render();
}
function reset(){board=Array(9).fill('');over=false;statusEl.textContent='轮到你落子（X）';render();}
document.getElementById('restart').onclick=reset;
reset();
&lt;/script&gt;
&lt;/body&gt;
&lt;/html&gt;
"""


def config_page(cfg):
    rows = [
        ("CPU 型号", cfg["cpu_model"]),
        ("逻辑 CPU 核数", cfg["cpu_count_logical"]),
        ("系统负载 (load average)", cfg["load_average"]),
        ("内存总量", cfg["memory_total"]),
        ("内存可用", cfg["memory_available"]),
        ("内存空闲", cfg["memory_free"]),
        ("磁盘总量 (根分区)", cfg["disk_root"]["total"]),
        ("磁盘已用 / 可用", f"{cfg['disk_root']['used']} / {cfg['disk_root']['free']}"),
        ("操作系统 / 内核", cfg["os"]),
        ("Python 版本", cfg["python_version"]),
        ("主机名 (容器内)", cfg["hostname"]),
        ("容器运行时间 (/proc/uptime)", cfg["container_uptime"]),
        ("本进程运行时间", f"{cfg['process_uptime_seconds']} 秒"),
        ("出口公网 IP (实测)", cfg["egress_public_ip"]),
        ("监听端口 ($PORT)", cfg["port_listening"]),
    ]
    trs = "\n".join(
        f"&lt;tr&gt;&lt;th&gt;{html.escape(k)}&lt;/th&gt;&lt;td&gt;{html.escape(str(v))}&lt;/td&gt;&lt;/tr&gt;" for k, v in rows
    )
    return f"""&lt;!doctype html&gt;
&lt;html lang="zh-CN"&gt;
&lt;head&gt;&lt;meta charset="utf-8"&gt;&lt;meta name="viewport" content="width=device-width, initial-scale=1"&gt;
&lt;title&gt;容器实测配置&lt;/title&gt;
&lt;style&gt;
body{{font-family:system-ui,-apple-system,"Segoe UI",sans-serif;margin:0;background:#0f172a;color:#e2e8f0}}
main{{max-width:720px;margin:0 auto;padding:28px 20px}}
h1{{font-size:24px}} p{{color:#94a3b8}}
table{{width:100%;border-collapse:collapse;background:#1e293b;border-radius:12px;overflow:hidden}}
th,td{{text-align:left;padding:11px 14px;border-bottom:1px solid #334155;font-size:15px}}
th{{color:#94a3b8;font-weight:600;width:42%}}
a{{color:#38bdf8}}
&lt;/style&gt;&lt;/head&gt;
&lt;body&gt;&lt;main&gt;
&lt;h1&gt;容器实测配置&lt;/h1&gt;
&lt;p&gt;下面是这个容器进程在运行时实测到的指标（每次打开页面重新测量出口 IP 等实时项）。只显示指标，不显示环境变量或任何凭据。&lt;/p&gt;
&lt;table&gt;{trs}&lt;/table&gt;
&lt;p&gt;&lt;a href="/"&gt;← 回到井字棋小游戏&lt;/a&gt; · &lt;a href="/api/config"&gt;JSON 版本&lt;/a&gt;&lt;/p&gt;
&lt;/main&gt;&lt;/body&gt;&lt;/html&gt;
"""


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):  # keep logs quiet
        pass

    def _send(self, body, content_type, status=200):
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            self._send(GAME_PAGE, "text/html; charset=utf-8")
        elif path == "/healthz":
            self._send(json.dumps({"ok": True}), "application/json")
        elif path == "/api/config":
            self._send(json.dumps(measured_config(), ensure_ascii=False, indent=2), "application/json; charset=utf-8")
        elif path == "/config":
            self._send(config_page(measured_config()), "text/html; charset=utf-8")
        else:
            self._send("Not found", "text/plain; charset=utf-8", 404)


def main():
    port = int(os.environ.get("PORT", "8000"))
    server = ThreadingHTTPServer(("0.0.0.0", port), Handler)
    print(f"listening on 0.0.0.0:{port}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
