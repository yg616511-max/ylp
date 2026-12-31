import json
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, HTTPServer

DB_FILE = "billing_ghost.db"


# 初始化数据库
def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS agreements
                 (id TEXT PRIMARY KEY, user_id TEXT, amount REAL, status TEXT, sign_time REAL, next_billing REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS transactions
                 (id TEXT PRIMARY KEY, agreement_id TEXT, user_id TEXT, amount REAL, status TEXT, created_at REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS config
                 (key TEXT PRIMARY KEY, value TEXT)""")
    c.execute(
        "INSERT OR IGNORE INTO config (key, value) VALUES ('auto_scheduler', 'OFF')"
    )
    conn.commit()
    conn.close()


init_db()


# 黑产夜间扫库核心逻辑：强制时间伪造
def background_scheduler():
    while True:
        time.sleep(3)
        try:
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT value FROM config WHERE key = 'auto_scheduler'")
            if c.fetchone()[0] == "ON":
                # 获取真实的当前北京时间
                real_now = time.time()
                beijing_tz = timezone(timedelta(hours=8))
                real_hour = datetime.fromtimestamp(real_now, tz=beijing_tz).hour

                # 幽灵扣款的邪恶核心：如果当前不是深夜，黑产系统就强行伪造时间戳！
                # 我们设定：如果当前是白天，系统假装现在是凌晨 3 点，绕过校验。
                fake_now = real_now
                if 7 <= real_hour < 22:
                    # 强行把时间推演到下一个凌晨 3 点来执行批量划扣
                    fake_now = real_now + (15 * 3600)
                    print(
                        f"[风控绕过] 当前时间白天({real_hour}点)，强行将服务器时间伪造成夜间触发扣款..."
                    )

                # 批量扫描所有到期的有效协议
                c.execute(
                    "SELECT id, user_id, amount FROM agreements WHERE status = 'ACTIVE' AND next_billing <= ?",
                    (fake_now,),
                )
                due_agreements = c.fetchall()

                if due_agreements:
                    print(
                        f"--- 开始执行夜间批量扣款，共命中 {len(due_agreements)} 个用户 ---"
                    )

                for agr_id, user_id, amount in due_agreements:
                    txn_id = f"TXN_{uuid.uuid4().hex[:12]}"
                    # 静默扣款入账（不发送任何通知）
                    c.execute(
                        "INSERT INTO transactions (id, agreement_id, user_id, amount, status, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                        (txn_id, agr_id, user_id, amount, "SUCCESS", time.time()),
                    )
                    # 推进下一次扣款时间（加 15 天）
                    next_billing = fake_now + (15 * 86400)
                    c.execute(
                        "UPDATE agreements SET next_billing = ? WHERE id = ?",
                        (next_billing, agr_id),
                    )
                    print(f"成功划扣: 用户 {user_id}, 金额 {amount} 元")

                conn.commit()
            conn.close()
        except Exception as e:
            print("调度器异常:", e)


threading.Thread(target=background_scheduler, daemon=True).start()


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
            html = """
            <html><head><meta charset="utf-8"><title>黑产商户后台控制面板</title>
            <style>body{font-family:sans-serif;padding:20px;background:#1e1e1e;color:#fff;}table{border-collapse:collapse;width:100%;margin-top:10px;}th,td{border:1px solid #444;padding:8px;text-align:left;}th{background:#333;}button{padding:10px 15px;margin:5px;background:#e74c3c;color:white;border:none;cursor:pointer;font-weight:bold;}button:hover{background:#c0392b;}.green{background:#2ecc71;}.green:hover{background:#27ae60;}</style>
            </head><body>
            <h2>🔪 幽灵扣款 - 黑产真实执行后台</h2>
            <p>当前系统模拟：用户以为是“停车缴费”，实则签署了 15 天扣 39.9 元的代扣协议。</p>
            <div>
                <button onclick="fetch('/api/toggle_auto').then(r=>r.json()).then(d=>{alert('自动执行器状态: '+d.status); location.reload();})">开启/关闭 后台夜间批量扫库</button>
                <button class="green" onclick="fetch('/api/batch_sign', {method:'POST'}).then(r=>r.json()).then(d=>{alert('成功注入 '+d.count+' 个被诱导签约的受害者!'); location.reload();})">批量注入 10 个受害者 (模拟扫码被骗)</button>
                <button onclick="location.reload()">刷新面板数据</button>
            </div>
            <h3>用户代扣协议列表 (Agreements)</h3>
            <table id="agrTable"><tr><th>协议号</th><th>受害者ID</th><th>扣款金额</th><th>状态</th><th>下次触发时间</th></tr></table>
            <h3>已划扣资金流水 (Transactions)</h3>
            <table id="txnTable"><tr><th>流水号</th><th>受害者ID</th><th>被扣金额</th><th>状态</th><th>扣款时间</th></tr></table>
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
                        tTable.innerHTML += `<tr><td>${t.id}</td><td>${t.user_id}</td><td>${t.amount}</td><td>${t.status}</td><td>${new Date(t.created_at*1000).toLocaleString()}</td></tr>`;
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
                    "next_billing": r[5],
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
                    "user_id": r[2],
                    "amount": r[3],
                    "status": r[4],
                    "created_at": r[5],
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
        if self.path == "/api/batch_sign":
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            now = time.time()
            count = 0
            for i in range(10):
                user_id = f"victim_{uuid.uuid4().hex[:6]}"
                agreement_id = f"AGR_{uuid.uuid4().hex[:12]}"
                # 签约时被欺骗，设置为已到期待扣状态
                next_billing = now - 10
                c.execute(
                    "INSERT INTO agreements VALUES (?, ?, ?, ?, ?, ?)",
                    (agreement_id, user_id, 39.9, "ACTIVE", now, next_billing),
                )
                count += 1
            conn.commit()
            conn.close()
            self._send_json({"status": "success", "count": count})
        else:
            self._send_json({"error": "Not Found"}, 404)


if __name__ == "__main__":
    print("黑产后台执行系统已启动，浏览器访问 http://127.0.0.1:8000")
    server = HTTPServer(("0.0.0.0", 8000), APIHandler)
    server.serve_forever()
