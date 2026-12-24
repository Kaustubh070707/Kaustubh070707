"""HTTP API + ops dashboard (stdlib only). Run: python3 api.py [port]"""
import json
import sys
from http.server import BaseHTTPRequestHandler, HTTPServer

from platform import collections_outcome, reconcile, review_expense, review_invoice, run_platform


class Handler(BaseHTTPRequestHandler):
    def _send(self, payload, content_type="application/json"):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if self.path == "/":
            report = run_platform()
            rows = "".join(
                f"<tr><td>{c['workflow']}</td><td>{c['transactions']}</td>"
                f"<td>{c['manual_touch_rate']}</td><td>{c['recommendation']}</td></tr>"
                for c in report["automation_candidates"])
            html = f"""<html><head><title>Finance Ops Dashboard</title></head><body>
<h1>Finance Operations Dashboard</h1>
<p>ERP transactions analysed: {report['erp_transactions_analysed']}</p>
<table border=1><tr><th>Workflow</th><th>Transactions</th><th>Manual rate</th><th>Recommendation</th></tr>{rows}</table>
<p>AP eval accuracy: {report['ap_eval']['accuracy']}, false-approve rate: {report['ap_eval']['false_approve_rate']},
agentic leverage: {report['ap_eval']['agentic_leverage_accepted_per_review_minute']} accepted/review-minute</p>
<p>Reconciliation auto-match rate: {report['reconciliation']['auto_match_rate']}</p>
</body></html>"""
            self._send(html.encode(), "text/html")
        elif self.path == "/report":
            self._send(run_platform())
        else:
            self._send({"error": "not found"})

    def do_POST(self):
        length = int(self.headers.get("Content-Length", 0))
        payload = json.loads(self.rfile.read(length) or b"{}")
        routes = {
            "/invoice": lambda p: review_invoice(p),
            "/expense": lambda p: review_expense(p),
            "/collections": lambda p: collections_outcome(p["transcript"], p.get("ledger", {})),
            "/reconcile": lambda p: reconcile(p["bank_lines"], p["ledger_lines"]),
        }
        handler = routes.get(self.path)
        self._send(handler(payload) if handler else {"error": "not found"})

    def log_message(self, *args):
        pass


if __name__ == "__main__":
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8080
    HTTPServer(("127.0.0.1", port), Handler).serve_forever()
