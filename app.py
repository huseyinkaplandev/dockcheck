import argparse, json, os
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from core import Store, Conflict, fixtures, ROOT

PUBLIC = {'/':('index.html','text/html'),'/app.js':('app.js','text/javascript'),'/style.css':('style.css','text/css'),'/vendor/bootstrap.min.css':('vendor/bootstrap.min.css','text/css')}
def handler(store, cases, origin, planner=None):
    class Handler(BaseHTTPRequestHandler):
        def respond(self, code, body, mime='application/json'):
            if mime == 'application/json':
                body = json.dumps(body, ensure_ascii=False).encode()
            self.send_response(code)
            self.send_header('Content-Type',f'{mime}; charset=utf-8')
            self.send_header('Content-Length',str(len(body)))
            self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Security-Policy',"default-src 'self'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            path = urlsplit(self.path).path
            if path in PUBLIC:
                name,mime = PUBLIC[path]
                return self.respond(200,(Path(ROOT)/'web'/name).read_bytes(),mime)
            if path == '/api/cases':
                return self.respond(200,[dict(id=c['id'],title=c['title'],decision=(store.review(c['id']) or {}).get('decision')) for c in cases.values()])
            parts = path.strip('/').split('/')
            if len(parts)==3 and parts[:2]==['api','cases'] and parts[2] in cases:
                id=parts[2]
                return self.respond(200,dict(case={k:v for k,v in cases[id].items() if k != "expected"},review=store.review(id)))
            self.respond(404,{'error':'Not found'})
        def do_POST(self):
            if self.headers.get('Origin') != origin or self.headers.get('Host') != urlsplit(origin).netloc:
                return self.respond(403,{'error':'Only requests from the local demo origin are accepted.'})
            parts = urlsplit(self.path).path.strip('/').split('/')
            if len(parts)!=4 or parts[:2]!=['api','cases'] or parts[2] not in cases or parts[3] not in ('propose','decide'):
                return self.respond(404,{'error':'Not found'})
            id=parts[2]
            try:
                if self.headers.get_content_type() != 'application/json':
                    raise ValueError('Expected JSON.')
                size=int(self.headers.get('Content-Length','0'))
                if not 1 <= size <= 4096:
                    raise ValueError('Invalid request size.')
                data=json.loads(self.rfile.read(size))
                if not isinstance(data,dict):
                    raise ValueError('Expected a JSON object.')
                if parts[3]=='propose':
                    review=store.propose(cases[id],planner)
                else:
                    review=store.decide(id,data.get('decision'),data.get('reason'))
                self.respond(200,review)
            except ValueError as e:
                self.respond(400,{'error':str(e)})
            except Conflict as e:
                self.respond(409,{'error':str(e)})
    return Handler
if __name__=='__main__':
    parser=argparse.ArgumentParser(description='Dockcheck local synthetic workflow demo')
    parser.add_argument('--port',type=int,default=8068)
    parser.add_argument('--db',default='dockcheck.sqlite3')
    parser.add_argument('--codex',action='store_true',help='Opt in to sending selected SYNTHETIC fields to authenticated Codex CLI')
    args=parser.parse_args()
    planner=None
    if args.codex:
        from planner import codex_plan
        planner=codex_plan
    srv=ThreadingHTTPServer(('127.0.0.1',args.port),BaseHTTPRequestHandler)
    origin=f'http://127.0.0.1:{srv.server_port}'
    srv.RequestHandlerClass=handler(Store(args.db),{c['id']:c for c in fixtures()},origin,planner)
    print(f'Dockcheck: {origin}',flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        srv.server_close()

