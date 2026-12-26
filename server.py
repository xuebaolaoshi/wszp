#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
卫戍协议 · 随机转盘（在线多人版） 服务端
- 纯标准库（无第三方依赖）
- 聊天室式「房间」：每个房间共享一份「每人一套」抽签结果
- SSE（Server-Sent Events）推送，实时同步到大屏
- 房间数据保存在内存 + rooms.json（重启后可恢复）
"""
import http.server
import json
import os
import queue
import re
import socketserver
import sys
import threading
import time
import urllib.parse

PORT = int(os.environ.get("PORT", "3000"))
ROOT = os.path.dirname(os.path.abspath(__file__))
INDEX = os.path.join(ROOT, "index.html")
DATA = os.path.join(ROOT, "rooms.json")

rooms = {}           # room -> {"entries": {id: entry}, "updated": t}
streams = {}         # room -> [queue.Queue]
lock = threading.Lock()


def norm_room(s):
    return re.sub(r"\s+", "", (s or "").strip().upper())[:12]


def load_rooms():
    global rooms
    try:
        with open(DATA, "r", encoding="utf-8") as f:
            rooms = json.load(f)
    except Exception:
        rooms = {}


def save_rooms():
    try:
        tmp = DATA + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(rooms, f, ensure_ascii=False)
        os.replace(tmp, DATA)
    except Exception:
        pass


def entries_of(room):
    r = rooms.get(room)
    if not r:
        return []
    return sorted(r.get("entries", {}).values(), key=lambda e: e.get("t", 0), reverse=True)


def broadcast(room):
    with lock:
        qs = list(streams.get(room, []))
    if not qs:
        return
    payload = json.dumps({"type": "state", "room": room, "entries": entries_of(room)},
                         ensure_ascii=False).encode("utf-8")
    for q in qs:
        try:
            q.put_nowait(payload)
        except Exception:
            pass


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, fmt, *args):
        pass

    def send_json(self, code, obj):
        b = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(b)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        try:
            self.wfile.write(b)
        except Exception:
            pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        q = urllib.parse.parse_qs(u.query)
        if u.path in ("/", "/index.html"):
            try:
                with open(INDEX, "rb") as f:
                    body = f.read()
            except Exception:
                self.send_json(500, {"error": "index.html missing"})
                return
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            try:
                self.wfile.write(body)
            except Exception:
                pass
            return
        if u.path == "/api/stream":
            room = norm_room((q.get("room") or [""])[0])
            if not room:
                self.send_json(400, {"error": "room required"})
                return
            self.do_sse(room)
            return
        if u.path == "/api/state":
            room = norm_room((q.get("room") or [""])[0])
            self.send_json(200, {"room": room, "entries": entries_of(room)})
            return
        if u.path == "/api/ping":
            self.send_json(200, {"ok": True, "t": time.time()})
            return
        self.send_json(404, {"error": "not found"})

    def do_POST(self):
        u = urllib.parse.urlparse(self.path)
        if u.path != "/api/action":
            self.send_json(404, {"error": "not found"})
            return
        try:
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(n, 30000))
            data = json.loads(raw.decode("utf-8"))
            if not isinstance(data, dict):
                raise ValueError("bad json")
        except Exception:
            self.send_json(400, {"error": "bad request"})
            return
        room = norm_room(data.get("room"))
        cid = str(data.get("id") or "")[:48]
        typ = data.get("type")
        if not room or not cid:
            self.send_json(400, {"error": "room/id required"})
            return
        name = str(data.get("name") or "选手")[:24]
        with lock:
            r = rooms.setdefault(room, {"entries": {}, "updated": time.time()})
            if typ == "publish":
                core = data.get("core") if isinstance(data.get("core"), dict) else {}
                minor = data.get("minor") if isinstance(data.get("minor"), dict) else {}
                strat = data.get("strategies") if isinstance(data.get("strategies"), list) else []
                arr = []
                for s in strat[:3]:
                    if isinstance(s, dict):
                        arr.append({"ini": str(s.get("ini", ""))[:24],
                                    "title": str(s.get("title", ""))[:40]})
                entry = {
                    "id": cid, "name": name,
                    "core": {"n": str(core.get("n", ""))[:24], "t": core.get("t", 0)},
                    "minor": {"n": str(minor.get("n", ""))[:24], "t": minor.get("t", 0)},
                    "strategies": arr,
                    "t": time.time(),
                }
                r["entries"][cid] = entry
                if len(r["entries"]) > 200:
                    oldest = sorted(r["entries"].values(), key=lambda x: x.get("t", 0))[:len(r["entries"]) - 200]
                    for o in oldest:
                        r["entries"].pop(o.get("id"), None)
            elif typ == "withdraw":
                r["entries"].pop(cid, None)
            else:
                self.send_json(400, {"error": "bad type"})
                return
            r["updated"] = time.time()
        broadcast(room)
        self.send_json(200, {"ok": True})

    def do_sse(self, room):
        q = queue.Queue(maxsize=80)
        with lock:
            streams.setdefault(room, []).append(q)
        try:
            self.close_connection = True
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-cache, no-transform")
            self.send_header("Connection", "close")
            self.send_header("X-Accel-Buffering", "no")
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()

            def chunk(payload):
                self.wfile.write(("%X\r\n" % len(payload)).encode("ascii") + payload + b"\r\n")
                self.wfile.flush()

            init = json.dumps({"type": "state", "room": room, "entries": entries_of(room)},
                              ensure_ascii=False).encode("utf-8")
            chunk(b"data: " + init + b"\n\n")
            while True:
                try:
                    payload = q.get(timeout=20)
                except queue.Empty:
                    chunk(b": ping\n\n")
                    continue
                chunk(b"data: " + payload + b"\n\n")
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError, OSError, ValueError):
            pass
        finally:
            with lock:
                lst = streams.get(room, [])
                if q in lst:
                    lst.remove(q)
                if not lst:
                    streams.pop(room, None)


class Server(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def cleaner():
    while True:
        time.sleep(1800)
        now = time.time()
        with lock:
            for room in list(rooms.keys()):
                if room not in streams and now - rooms[room].get("updated", 0) > 12 * 3600:
                    rooms.pop(room, None)


def main():
    threading.Thread(target=cleaner, daemon=True).start()
    srv = Server(("0.0.0.0", PORT), Handler)
    print("listening on 0.0.0.0:%d" % PORT, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
