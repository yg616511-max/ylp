import json
import sqlite3
import threading
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

DB_FILE = "billing_prod.db"


# ---------------- 初始化数据库 ----------------
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS agreements
                 (id TEXT PRIMARY KEY, user_id TEXT, amount REAL, status TEXT, next_billing REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS transactions
                 (id TEXT PRIMARY KEY, agreement_id TEXT, amount REAL, status TEXT, created_at REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS config
                 (key TEXT PRIMARY KEY, value TEXT)""")
    # 初始化系统配置
    c.execute(
        "INSERT OR IGNORE INTO config (key, value) VALUES ('auto_scheduler', 'OFF')"
    )
    c.execute(
        "INSERT OR IGNORE INTO config (key, value) VALUES ('bypass_time_window', 'TRUE')"
    )
    conn.commit()
    conn.close()


init_db()


# ---------------- 后台静默定时任务 ----------------
def background_scheduler():
    """每 5 秒扫描一次数据库，如果配置开启，自动对到期协议发起扣款"""
    while True:
        time.sleep(5)
        try:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            # 检查自动扣款开关
            c.execute("SELECT value FROM config WHERE key = 'auto_scheduler'")
            auto_on = c.fetchone()[0] == "ON"
            if auto_on:
                now = time.time()
                # 查找已到期的 ACTIVE 协议
                c.execute(
                    "SELECT id, amount FROM agreements WHERE status = 'ACTIVE' AND next_billing <= ?",
                    (now,),
                )
                due_agreements = c.fetchall()
                for agr_id, amount in due_agreements:
                    # 生成静默扣款订单
                    txn_id = f"TXN_{uuid.uuid4().hex[:12]}"
                    c.execute(
                        "INSERT INTO transactions (id, agreement_id, amount, status, created_at) VALUES (?, ?, ?, ?, ?)",
                        (txn_id, agr_id, amount, "SUCCESS", time.time()),
                    )
                    # 推进下一次扣款时间（加 24 小时）
                    next_billing = now + 86400
                    c.execute(
                        "UPDATE agreements SET next_billing = ? WHERE id = ?",
                        (next_billing, agr_id),
                    )
                conn.commit()
            conn.close()
        except Exception as e:
            print("调度器异常:", e)


# 启动后台调度线程
threading.Thread(target=background_scheduler, daemon=True).start()


# ---------------- HTTP API 路由 ----------------
class APIHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def _send_html(self, html):
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def do_GET(self):
        if self.path == "/":
            # 提供一个可视化控制面板
            html = """
            <html><head><meta charset="utf-8"><title>幽灵扣款控制台</title>
            <style>body{font-family:sans-serif;padding:20px;background:#f4f4f9;}table{border-collapse:collapse;width:100%;margin-top:10px;}th,td{border:1px solid #ddd;padding:8px;text-align:left;}th{background:#eee;}button{padding:8px 12px;margin:5px;}</style>
            </head><body>
            <h2>幽灵扣款 - 核心链路落地产物</h2>
            <div>
                <button onclick="fetch('/api/toggle_auto').then(r=>r.json()).then(d=>alert('自动扣款开关状态: '+d.status))">切换自动静默扣款 (ON/OFF)</button>
                <button onclick="location.reload()">刷新面板数据</button>
            </div>
            <h3>1. 代扣协议列表 (Agreements)</h3>
            <table id="agrTable"><tr><th>协议号</th><th>用户</th><th>金额</th><th>状态</th><th>下次扣款时间</th></tr></table>
            <h3>2. 扣款流水记录 (Transactions)</h3>
            <table id="txnTable"><tr><th>流水号</th><th>协议号</th><th>金额</th><th>状态</th><th>扣款时间</th></tr></table>
            <script>
                async function loadData() {
                    const aRes = await fetch('/api/agreements'); const aData = await aRes.json();
                    const aTable = document.getElementById('agrTable');
                    aData.agreements.forEach(a => {
                        aTable.innerHTML += `<tr><td>${a.id}</td><td>${a.user_id}</td><td>${a.amount}</td><td>${a.status}</td><td>${new Date(a.next_billing*1000).toLocaleString()}</td></tr>`;
                    });
                    const tRes = await fetch('/api/transactions'); const tData = await tRes.json();
                    const tTable = document.getElementById('txnTable');
                    tData.transactions.forEach(t => {
                        tTable.innerHTML += `<tr><td>${t.id}</td><td>${t.agreement_id}</td><td>${t.amount}</td><td>${t.status}</td><td>${new Date(t.created_at*1000).toLocaleString()}</td></tr>`;
                    });
                }
                loadData();
            </script>
            </body></html>
            """
            self._send_html(html)

        elif self.path == "/api/agreements":
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT * FROM agreements")
            data = [
                {
                    "id": r[0],
                    "user_id": r[1],
                    "amount": r[2],
                    "status": r[3],
                    "next_billing": r[4],
                }
                for r in c.fetchall()
            ]
            conn.close()
            self._send_json({"agreements": data})

        elif self.path == "/api/transactions":
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT * FROM transactions")
            data = [
                {
                    "id": r[0],
                    "agreement_id": r[1],
                    "amount": r[2],
                    "status": r[3],
                    "created_at": r[4],
                }
                for r in c.fetchall()
            ]
            conn.close()
            self._send_json({"transactions": data})

        elif self.path == "/api/toggle_auto":
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT value FROM config WHERE key = 'auto_scheduler'")
            current = c.fetchone()[0]
            new_val = "OFF" if current == "ON" else "ON"
            c.execute(
                "UPDATE config SET value = ? WHERE key = 'auto_scheduler'", (new_val,)
            )
            conn.commit()
            conn.close()
            self._send_json({"status": new_val})

        else:
            self._send_json({"error": "Not Found"}, 404)

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        try:
            req = json.loads(post_data)
        except:
            req = {}

        if self.path == "/api/sign":
            # 模拟签约，将下次扣款设为 3 秒后（方便观察自动调度）
            agreement_id = f"AGR_{uuid.uuid4().hex[:12]}"
            next_billing = time.time() + 3
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute(
                "INSERT INTO agreements VALUES (?, ?, ?, ?, ?)",
                (
                    agreement_id,
                    req.get("user_id", "unknown"),
                    req.get("amount", 39.9),
                    "ACTIVE",
                    next_billing,
                ),
            )
            conn.commit()
            conn.close()
            self._send_json({"status": "success", "agreement_id": agreement_id})
        else:
            self._send_json({"error": "Not Found"}, 404)


if __name__ == "__main__":
    port = 8000
    print(f"完整版落地产物已启动，请用浏览器访问 http://127.0.0.1:{port}")
    server = HTTPServer(("0.0.0.0", port), APIHandler)
    server.serve_forever()
