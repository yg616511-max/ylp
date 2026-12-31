import json
import sqlite3
import time
import uuid
from http.server import BaseHTTPRequestHandler, HTTPServer

DB_FILE = "billing_prod.db"


def init_db():
    conn = sqlite3.connect(DB_FILE)
    c = conn.cursor()
    c.execute("""CREATE TABLE IF NOT EXISTS agreements
                 (id TEXT PRIMARY KEY, user_id TEXT, amount REAL, status TEXT, next_billing REAL)""")
    c.execute("""CREATE TABLE IF NOT EXISTS transactions
                 (id TEXT PRIMARY KEY, agreement_id TEXT, amount REAL, status TEXT, created_at REAL)""")
    conn.commit()
    conn.close()


init_db()


class APIHandler(BaseHTTPRequestHandler):
    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def do_POST(self):
        content_length = int(self.headers.get("Content-Length", 0))
        post_data = self.rfile.read(content_length)
        try:
            req = json.loads(post_data)
        except:
            self._send_json({"error": "Invalid JSON"}, 400)
            return

        if self.path == "/api/sign":
            agreement_id = f"AGR_{uuid.uuid4().hex[:12]}"
            next_billing = time.time() + 86400
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute(
                "INSERT INTO agreements VALUES (?, ?, ?, ?, ?)",
                (
                    agreement_id,
                    req.get("user_id"),
                    req.get("amount"),
                    "ACTIVE",
                    next_billing,
                ),
            )
            conn.commit()
            conn.close()
            self._send_json(
                {
                    "status": "success",
                    "agreement_id": agreement_id,
                    "next_billing": next_billing,
                }
            )

        elif self.path == "/api/charge":
            agreement_id = req.get("agreement_id")
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute(
                "SELECT status, amount FROM agreements WHERE id = ?", (agreement_id,)
            )
            row = c.fetchone()
            if not row or row[0] != "ACTIVE":
                conn.close()
                self._send_json({"error": "协议无效或未激活"}, 400)
                return

            amount = row[1]
            txn_id = f"TXN_{uuid.uuid4().hex[:12]}"
            c.execute(
                "INSERT INTO transactions VALUES (?, ?, ?, ?, ?)",
                (txn_id, agreement_id, amount, "INITIATED", time.time()),
            )
            conn.commit()
            conn.close()
            self._send_json(
                {
                    "status": "initiated",
                    "transaction_id": txn_id,
                    "gateway_payload": {
                        "agreement_id": agreement_id,
                        "amount": amount,
                        "currency": "CNY",
                        "idempotency_key": txn_id,
                    },
                }
            )

        elif self.path == "/api/webhook":
            txn_id = req.get("transaction_id")
            status = req.get("status", "SUCCESS")
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute(
                "UPDATE transactions SET status = ? WHERE id = ?", (status, txn_id)
            )
            conn.commit()
            conn.close()
            self._send_json({"status": "received"})

        else:
            self._send_json({"error": "Not Found"}, 404)

    def do_GET(self):
        if self.path == "/api/agreements":
            conn = sqlite3.connect(DB_FILE)
            c = conn.cursor()
            c.execute("SELECT * FROM agreements")
            rows = c.fetchall()
            conn.close()
            data = [
                {"id": r[0], "user_id": r[1], "amount": r[2], "status": r[3]}
                for r in rows
            ]
            self._send_json({"agreements": data})
        else:
            self._send_json({"error": "Not Found"}, 404)


if __name__ == "__main__":
    print("生产级 API 服务已启动，监听端口 8000...")
    server = HTTPServer(("0.0.0.0", 8000), APIHandler)
    server.serve_forever()
