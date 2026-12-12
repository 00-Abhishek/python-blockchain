"""Local demo server. No external scripts, network calls or file serving."""
from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
from urllib.parse import parse_qs

CSS = """
*{box-sizing:border-box}body{margin:0;color:#192736;background:#f6f7f4;font:16px/1.55 system-ui,sans-serif}
main{width:min(940px,92%);margin:0 auto;padding-bottom:4rem}
header,.row{display:flex;align-items:center;gap:12px;flex-wrap:wrap}
header{border-bottom:1px solid #d5dbda;padding:22px 0;margin-bottom:36px;justify-content:space-between}
header b{letter-spacing:-.5px;font-size:20px}header b:before{content:"";background:var(--accent);
display:inline-block;width:13px;height:13px;transform:rotate(45deg);margin:0 12px 0 3px}
small,code,.kicker{font:13px/1.45 ui-monospace,Consolas,monospace;overflow-wrap:anywhere}
.kicker,small{color:var(--accent);font-weight:650;letter-spacing:.06em;text-transform:uppercase}
h1{margin:8px 0;font-size:clamp(32px,5vw,52px);line-height:1.1;letter-spacing:-.05em}
p{color:#4c5b69;margin:6px 0 14px}section{background:white;border:1px solid #dce1e1;
border-radius:14px;padding:clamp(16px,3vw,28px);margin:19px 0}
h2,h3{margin:0 0 7px;font-size:20px;line-height:1.35;overflow-wrap:anywhere}
input,select,button,textarea{font:inherit;border-radius:8px;padding:11px 14px;border:1px solid #bdc8c8;
background:white;max-width:100%;min-width:0;color:inherit}input,textarea{flex:1;min-width:120px}
textarea{width:100%;resize:vertical}input[type=checkbox]{min-width:0;accent-color:var(--accent)}
button{background:var(--accent);color:white;font-weight:600;cursor:pointer;border-color:transparent}
button:hover{filter:brightness(1.12)}button.alt{background:#eef1f1;color:#294052;font-size:14px;padding:8px 12px}
article{padding:18px 0;border-top:1px solid #dde3e3}article:first-child{border:0;padding-top:0}
article:last-child,article p:last-child{padding-bottom:0;margin-bottom:0}
span.score{float:right;margin-left:10px;color:var(--accent);font:600 15px/1.5 Consolas,monospace}
label{display:block;font-size:14px;color:#435666}label input:not([type=checkbox]){display:block;width:100%}
.big{font-weight:650;font-size:30px;letter-spacing:-1px}hr{border:0;border-top:1px solid #d5dbda}
svg{display:block;width:100%;height:auto}table{width:100%;border-collapse:collapse;text-align:left}
td,th{padding:7px;border-bottom:1px solid #e5e9e8}a{color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(310px,100%),1fr));gap:18px}
.grid section{margin:0}.error{color:#a12c24}footer{margin-top:2rem;color:#61717a;font-size:13px}
"""


def serve(name, accent, render, port, api=None):
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, content, mime="text/html"):
            data = content.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Security-Policy",
                             "default-src 'none'; style-src 'unsafe-inline'; "
                             "form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
            self.end_headers()
            self.wfile.write(data)

        def handle_request(self):
            host = self.headers.get("Host", "")
            if host not in {f"127.0.0.1:{port}", f"localhost:{port}"}:
                return self.send_error(403)
            if self.headers.get("Origin", f"http://{host}") != f"http://{host}":
                return self.send_error(403)
            is_api = self.path != "/"
            if is_api and api is None:
                return self.send_error(404)
            try:
                params = {}
                if self.command == "POST":
                    length = int(self.headers.get("Content-Length", 0))
                    if not 0 < length <= 65536:
                        return self.send_error(413)
                    raw = self.rfile.read(length).decode("utf-8")
                    if is_api:
                        if self.headers.get_content_type() != "application/json":
                            return self.send_error(415)
                        params = json.loads(raw)
                        if not isinstance(params, dict):
                            raise ValueError("Expected a JSON object.")
                    else:
                        params = {k: v[0] for k, v in parse_qs(raw, keep_blank_values=True).items()}
                if is_api:
                    status, result = api(self.command, self.path, params)
                    return self.reply(status, json.dumps(result), "application/json")
                body, status = render(params), 200
            except (ValueError, KeyError) as exc:
                if is_api:
                    return self.reply(400, json.dumps({"error": str(exc)}), "application/json")
                body = f'<section class="error">{escape(str(exc))}</section><a href="/">Try again</a>'
                status = 400
            self.reply(status, f"""<!DOCTYPE html><html lang="en"><meta charset="utf-8">
            <meta name="viewport" content="width=device-width, initial-scale=1">
            <title>{name}</title><style>:root{{--accent:{accent}}}{CSS}</style>
            <main><header><b>{name}</b><small>Python / Local demo</small></header>
            {body}<footer>Runs on this computer · Stop the server with Ctrl+C</footer></main></html>""")

        do_GET = do_POST = handle_request

    with HTTPServer(("127.0.0.1", port), Handler) as server:
        print(f"{name} · http://127.0.0.1:{port} · Ctrl+C to stop", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass
