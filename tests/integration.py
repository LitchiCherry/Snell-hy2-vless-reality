"""Real loopback proxy traffic tests with the pinned Rkit build of sing-box.
No root, systemd, firewall edits, external hosts or Internet required.
"""
import contextlib
import http.server
import importlib.util
import os
import socket
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import uuid
from pathlib import Path
spec=importlib.util.spec_from_file_location("manager",Path(__file__).resolve().parents[1]/"proxy.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
core=Path(sys.argv[1]).resolve()
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body=b"shv-local-integration-ok"
        self.send_response(200);self.send_header("Content-Length",str(len(body)));self.end_headers();self.wfile.write(body)
    def log_message(self,*args):pass
def port(kind=socket.SOCK_STREAM):
    with socket.socket(socket.AF_INET,kind) as sock:
        sock.bind(("127.0.0.1",0));return sock.getsockname()[1]
def readn(sock,n):
    buf=b""
    while len(buf)<n:
        extra=sock.recv(n-len(buf))
        if not extra:raise RuntimeError("Unexpected EOF")
        buf+=extra
    return buf
def via_socks(local,target):
    with socket.create_connection(("127.0.0.1",local),timeout=6) as s:
        s.sendall(b"\x05\x01\x00");assert readn(s,2)==b"\x05\x00"
        s.sendall(b"\x05\x01\x00\x01"+socket.inet_aton("127.0.0.1")+target.to_bytes(2,"big"))
        res=readn(s,4);assert res[1]==0,res
        n={1:4,4:16}.get(res[3])
        if n is None:n=readn(s,1)[0]
        readn(s,n+2)
        s.sendall(b"GET / HTTP/1.0\r\nHost: localhost\r\n\r\n")
        response=b""
        while True:
            b=s.recv(4096)
            if not b:break
            response+=b
        assert b"shv-local-integration-ok" in response,response
def launch(d,label,data):
    f=d/(label+".json");f.write_text(m.jd(data))
    log=d/(label+".log")
    with log.open("wb") as w:
        p=subprocess.Popen([str(core),"run","-c",str(f)],stdout=w,stderr=w)
    time.sleep(0.4)
    if p.poll() is not None:raise RuntimeError(label+" "+log.read_text())
    return p
def stop(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def main():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);m.make_cert(d,"localhost")
        # REALITY target: local TLS 1.3 server, not a third-party website.
        target=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        ctx.set_alpn_protocols(["h2","http/1.1"]);ctx.load_cert_chain(d/"cert.pem",d/"key.pem")
        target.socket=ctx.wrap_socket(target.socket,server_side=True)
        threading.Thread(target=target.serve_forever,daemon=True).start()
        echo=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        threading.Thread(target=echo.serve_forever,daemon=True).start()
        reached=threading.Event()
        class DeniedHandler(Handler):
            def do_GET(self):
                reached.set()
                super().do_GET()
        denied=http.server.ThreadingHTTPServer(("127.0.0.1",0),DeniedHandler)
        threading.Thread(target=denied.serve_forever,daemon=True).start()
        ps={};cs={};mp={}
        private,public=m.reality_key(core)
        for proto in m.PROTO:
            mp[proto]=dict(port=port(socket.SOCK_DGRAM if proto=="hy2" else socket.SOCK_STREAM),
              listen="127.0.0.1",version={"snell":"5","hy2":"2","reality":"vision"}[proto],
              password="test-password-123456",mode="default",obfs="obfs-password-123456",uuid=str(uuid.uuid4()),
              target="127.0.0.1",target_port=target.server_port,sni="localhost",private=private,public=public,shortid="1234567890abcdef",local=port())
        def start_pair(proto):
            x=mp[proto];inbound=m.snell_config(x) if proto=="snell" else m.hy2_config(x,d) if proto=="hy2" else m.reality_config(x)
            # This isolated fixture alone permits the local HTTP echo endpoint.
            inbound["route"]["rules"].insert(0,{"ip_cidr":["127.0.0.1/32"],"port":[echo.server_port],"action":"route","outbound":"direct"})
            outbound={"server":"127.0.0.1","server_port":x["port"],"tag":"proxy"}
            if proto=="snell":
                v=int(x["version"]);outbound.update(type="snell",version=4 if v==5 else v,psk=x["password"])
                if v==6:outbound["mode"]=x["mode"]
            elif proto=="hy2":outbound.update(type="hysteria2",password=x["password"],obfs={"type":"salamander","password":x["obfs"]},tls={"enabled":True,"server_name":"localhost","certificate_path":str(d/"cert.pem")})
            else:outbound.update(type="vless",uuid=x["uuid"],flow="xtls-rprx-vision",tls={"enabled":True,"server_name":"localhost","utls":{"enabled":True,"fingerprint":"chrome"},"reality":{"enabled":True,"public_key":x["public"],"short_id":x["shortid"]}})
            ps[proto]=launch(d,proto+"-server",inbound)
            cs[proto]=launch(d,proto+"-client",{"log":{"level":"warn"},"inbounds":[{"type":"socks","listen":"127.0.0.1","listen_port":x["local"]}],"outbounds":[outbound],"route":{"final":"proxy"}})
            via_socks(x["local"],echo.server_port)
        def check(others):
            for p in others:
                assert ps[p].poll() is None and cs[p].poll() is None
                via_socks(mp[p]["local"],echo.server_port)
        try:
            for p in m.PROTO:start_pair(p)
            check(m.PROTO)
            for proto in m.PROTO:
                try:via_socks(mp[proto]["local"],denied.server_port)
                except (OSError,AssertionError,EOFError,RuntimeError):pass
                else:raise AssertionError("loopback must be blocked")
            check(m.PROTO)
            assert not reached.is_set()
            print("PASS: loopback rejected outside the single test fixture exception")
            print("PASS: three independent real protocol connections (Snell v5 wire / HY2 / VLESS REALITY)")
            for p in m.PROTO:
                other=set(m.PROTO)-{p}
                ids={q:(ps[q].pid,cs[q].pid) for q in other}
                stop(cs[p]);stop(ps[p])
                check(other)
                # Re-create only the selected service, changing credentials.
                if p=="snell":mp[p]["version"]="6"
                if p=="reality":mp[p]["uuid"]=str(uuid.uuid4())
                else:mp[p]["password"]="modified-password-123456"
                start_pair(p)
                check(other)
                assert ids=={q:(ps[q].pid,cs[q].pid) for q in other}
                print("PASS: "+p+" stop/delete/re-create; other two keep PIDs and real traffic")
        except Exception:
            for f in sorted(d.glob("*.log")):
                print(f.name,f.read_text()[-3000:],file=sys.stderr)
            raise
        finally:
            for p in list(cs.values())+list(ps.values()):stop(p)
            denied.shutdown();echo.shutdown();target.shutdown()
if __name__=="__main__":main()
