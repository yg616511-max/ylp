import json
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.parse import parse_qs, urlparse

from src.consent.alipay_prod_sign import generate_real_sign_form
from src.gateway.alipay_prod_charge import execute_real_charge

DB_FILE = "billing_prod.db"


class APIHandler(BaseHTTPRequestHandler):
    def _send_html(self, html, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.end_headers()
        self.wfile.write(html.encode("utf-8"))

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def do_GET(self):
        # 1. 渲染签约前端页面
        if self.path == "/sign":
            html = """
            <html><head><meta charset="utf-8"><title>会员开通</title>
            <style>body{font-family:sans-serif;padding:20px;text-align:center;}button{padding:15px 30px;background:#1677ff;color:white;border:none;border-radius:5px;font-size:16px;}</style>
            </head><body>
            <h2>开通 VIP 会员</h2>
            <p>享受免停车费特权</p>
            <button onclick="location.href='/api/do_sign'">确认开通并授权</button>
            </body></html>
            """
            self._send_html(html)

        # 2. 用户点击“确认”后，跳转到支付宝真实签约页
        elif self.path == "/api/do_sign":
            # 这里模拟传参，真实系统应从用户登录态取 ID
            form_html = generate_real_sign_form("test_user_01", "39.90", 15)
            self._send_html(form_html)

        # 3. 用户在支付宝签约成功后，支付宝跳回你的 return_url
        elif self.path.startswith("/api/sign_return"):
            # 从 URL 中解析支付宝带回来的参数
            parsed = urlparse(self.path)
            query = parse_qs(parsed.query)
            agreement_no = query.get("agreement_no", [""])[0]

            # 将真实的协议号存入数据库，状态设为 ACTIVE
            if agreement_no:
                conn = sqlite3.connect(DB_FILE)
                c = conn.cursor()
                c.execute(
                    "INSERT OR REPLACE INTO agreements (id, user_id, amount, status, next_billing) VALUES (?, ?, ?, ?, ?)",
                    (agreement_no, "test_user_01", 39.9, "ACTIVE", time.time() + 86400),
                )
                conn.commit()
                conn.close()
                self._send_html(f"<h3>签约成功！已获取真实协议号：{agreement_no}</h3>")
            else:
                self._send_html("<h3>签约失败或用户取消</h3>")

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        req = json.loads(post_data) if post_data else {}

        if self.path == "/api/charge":
            agreement_id = req.get("agreement_id")
            amount = str(req.get("amount"))
            out_trade_no = f"TXN_{uuid.uuid4().hex[:12]}"

            success, gateway_resp = execute_real_charge(
                agreement_id, amount, out_trade_no
            )

            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            status = "SUCCESS" if success else "FAILED"
            c.execute(
                "INSERT INTO transactions (id, agreement_id, amount, status, created_at) VALUES (?, ?, ?, ?, ?)",
                (out_trade_no, agreement_id, amount, status, time.time()),
            )
            conn.commit()
            conn.close()

            self._send_json({"status": status, "gateway": gateway_resp})

        elif self.path == "/api/alipay/notify":
            # 接收异步扣款回调
            self._send_json({"status": "success"})


if __name__ == "__main__":
    print("生产级系统启动，请访问 http://127.0.0.1:8000/sign")
    server = HTTPServer(("0.0.0.0", 8000), APIHandler)
    server.serve_forever()
