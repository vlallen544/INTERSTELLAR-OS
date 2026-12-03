#!/usr/bin/env python3
"""Optional loopback gallery. Python standard library only; no remote services."""
import argparse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import mimetypes
from pathlib import Path
import secrets
import subprocess
import sys
import urllib.parse
import webbrowser

ROOT=Path(__file__).resolve().parents[1]
TOKEN=secrets.token_urlsafe(32)
SLUGS=('gargantua','endurance','millers-planet','tesseract')

class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'

    def log_message(self, *args):
        pass  # Request URLs never enter a log.

    def valid_host(self):
        return self.headers.get('Host')==f'127.0.0.1:{self.server.server_port}'

    def authorized(self):
        return secrets.compare_digest(self.headers.get('Authorization',''),'Bearer '+TOKEN)

    def respond(self,code,data,content='application/json; charset=utf-8'):
        payload=json.dumps(data).encode() if isinstance(data,(dict,list)) else data
        self.send_response(code)
        self.send_header('Content-Type',content)
        self.send_header('Content-Length',str(len(payload)))
        self.send_header('Cache-Control','no-store' if 'json' in content else 'private, max-age=3600')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; script-src 'self'; style-src 'self'; connect-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        if not self.valid_host(): return self.respond(403,{'error':'Invalid host'})
        path=urllib.parse.urlsplit(self.path).path
        if path=='/api/status':
            if not self.authorized(): return self.respond(401,{'error':'Launch the gallery from its shortcut to authorize this session.'})
            return self.dispatch_cli(['status'])
        if path=='/api/catalog':
            return self.respond(200,{'themes':json.loads((ROOT/'config/themes.json').read_text()),
                'wallpapers':json.loads((ROOT/'config/wallpapers.json').read_text())})
        if path=='/': target=ROOT/'gallery/index.html'
        elif path in ('/app.js','/style.css'): target=ROOT/'gallery'/path[1:]
        elif path.startswith(('/assets/thumbnails/','/assets/wallpapers/')):
            target=(ROOT/urllib.parse.unquote(path[1:])).resolve()
            if not any(base.resolve() in target.parents for base in (ROOT/'assets/thumbnails',ROOT/'assets/wallpapers')):
                return self.respond(403,{'error':'Invalid image path'})
        else: return self.respond(404,{'error':'Not found'})
        if not target.is_file(): return self.respond(404,{'error':'File unavailable'})
        return self.respond(200,target.read_bytes(),mimetypes.guess_type(str(target))[0] or 'application/octet-stream')

    def dispatch_cli(self,args):
        try:
            result=subprocess.run([sys.executable,str(ROOT/'scripts/interstellar.py'),*args],
                capture_output=True,text=True,timeout=120)
            if result.returncode: return self.respond(400,{'error':result.stderr.strip()[:1600]})
            return self.respond(200,json.loads(result.stdout))
        except (subprocess.TimeoutExpired,json.JSONDecodeError) as e:
            return self.respond(500,{'error':'The desktop command did not finish cleanly. Inspect desktop state before retrying. '+str(e)[:100]})

    def do_POST(self):
        origin=self.headers.get('Origin')
        expected=f'http://127.0.0.1:{self.server.server_port}'
        if not self.valid_host() or not self.authorized() or (origin and origin!=expected):
            return self.respond(403,{'error':'Unauthorized gallery request'})
        if self.headers.get('Content-Type','').split(';')[0]!='application/json':
            return self.respond(415,{'error':'JSON required'})
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096: raise ValueError('Invalid request size')
            data=json.loads(self.rfile.read(size))
            if not isinstance(data,dict): raise ValueError('JSON object required')
            slug=data.get('theme')
            if slug not in SLUGS: raise ValueError('Unknown environment')
            path=urllib.parse.urlsplit(self.path).path
            if path=='/api/theme': args=['theme',slug]
            elif path=='/api/wallpaper':
                selection=data.get('wallpaper','random')
                if not isinstance(selection,str) or (selection!='random' and selection not in [f'{i:02}' for i in range(1,9)]):
                    raise ValueError('Unknown wallpaper')
                args=['wallpaper',slug,selection]
            elif path=='/api/rotation':
                if not isinstance(data.get('enabled'),bool) or type(data.get('interval')) is not int or data['interval'] not in (900,1800,3600,21600,86400):
                    raise ValueError('Invalid rotation setting')
                args=['rotation',slug,'on' if data['enabled'] else 'off',str(data['interval'])]
            else: return self.respond(404,{'error':'Unknown action'})
            return self.dispatch_cli(args)
        except (ValueError,TypeError,json.JSONDecodeError) as e:
            return self.respond(400,{'error':str(e)})

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--open',action='store_true',help='Open browser on startup')
    parser.add_argument('--port',type=int,default=0,help='0 chooses a free loopback port')
    args=parser.parse_args()
    with ThreadingHTTPServer(('127.0.0.1',args.port),Handler) as server:
        server.daemon_threads=True
        url=f'http://127.0.0.1:{server.server_port}/#token={TOKEN}'
        print('Interstellar OS local gallery: '+url,flush=True)
        print('Close with Ctrl+C. No cloud connection. No autostart service.',flush=True)
        if args.open: webbrowser.open(url)
        try: server.serve_forever(poll_interval=0.5)
        except KeyboardInterrupt: pass

if __name__=='__main__': main()
