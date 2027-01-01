"""Real loopback proxy traffic tests with the pinned Rkit build of sing-box.
The default suite uses loopback. --hopping adds isolated network namespace traffic.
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
from unittest.mock import patch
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
def via_socks(local,target,address="127.0.0.1",host="localhost"):
    with socket.create_connection((address,local),timeout=20) as s:
        s.sendall(b"\x05\x01\x00");assert readn(s,2)==b"\x05\x00"
        s.sendall(b"\x05\x01\x00\x01"+socket.inet_aton("127.0.0.1")+target.to_bytes(2,"big"))
        res=readn(s,4);assert res[1]==0,res
        n={1:4,4:16}.get(res[3])
        if n is None:n=readn(s,1)[0]
        readn(s,n+2)
        s.sendall(f"GET / HTTP/1.0\r\nHost: {host}\r\n\r\n".encode("ascii"))
        response=b""
        while True:
            b=s.recv(4096)
            if not b:break
            response+=b
        assert b"shv-local-integration-ok" in response,response
def via_socks_udp(local):
    with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as echo, socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as udp:
        echo.bind(("127.0.0.1",0))
        echo.settimeout(20)
        udp.settimeout(20)
        with socket.create_connection(("127.0.0.1",local),timeout=20) as ctrl:
            ctrl.sendall(b"\x05\x01\x00")
            assert readn(ctrl,2)==b"\x05\x00"
            ctrl.sendall(b"\x05\x03\x00\x01"+b"\x00"*6)
            assert readn(ctrl,4)==b"\x05\x00\x00\x01"
            relay_ip=socket.inet_ntoa(readn(ctrl,4))
            relay_port=int.from_bytes(readn(ctrl,2),"big")
            frame=b"\x00\x00\x00\x01"+socket.inet_aton("127.0.0.1")+echo.getsockname()[1].to_bytes(2,"big")
            udp.sendto(frame+b"rkit-udp",("127.0.0.1" if relay_ip=="0.0.0.0" else relay_ip,relay_port))
            data, peer=echo.recvfrom(2048)
            assert data==b"rkit-udp"
            echo.sendto(b"rkit-reply",peer)
            payload,_=udp.recvfrom(2048)
            assert payload==frame+b"rkit-reply"


def launch(d,label,data,prefix=()):
    level = "debug" if data.get("log", {}).get("level") == "debug" else "info"
    data = dict(data, log={"level": level, "disabled": False})
    f=d/(label+".json");f.write_text(m.jd(data))
    log=d/(label+".log")
    with log.open("wb") as w:
        p=subprocess.Popen([*prefix,str(core),"--disable-color","run","-c",str(f)],stdout=w,stderr=w)
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline and p.poll() is None:
        if "sing-box started" in log.read_text():
            return p
        time.sleep(0.1)
    stop(p)
    raise RuntimeError(f"{label} failed to start: {log.read_text()}")
def stop(p):
    if p.poll() is None:
        p.terminate()
        try:p.wait(timeout=5)
        except subprocess.TimeoutExpired:p.kill();p.wait()
def main():
    with tempfile.TemporaryDirectory() as t:
        d=Path(t);m.make_cert(d,"www.bing.com")
        (d/"target").mkdir();m.make_cert(d/"target","localhost")
        # REALITY target: local TLS 1.3 server, not a third-party website.
        target=http.server.ThreadingHTTPServer(("127.0.0.1",0),Handler)
        ctx=ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER);ctx.minimum_version=ssl.TLSVersion.TLSv1_3
        ctx.set_alpn_protocols(["h2","http/1.1"]);ctx.load_cert_chain(d/"target/cert.pem",d/"target/key.pem")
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
              password="test-password-123456",mode="default",tfo=True,obfs="obfs-password-123456",uuid=str(uuid.uuid4()),
              target="127.0.0.1",target_port=target.server_port,sni="localhost",private=private,public=public,shortid="1234567890abcdef",local=port())
        def start_pair(proto):
            x=mp[proto];inbound=m.snell_config(x) if proto=="snell" else m.hy2_config(x,d) if proto=="hy2" else m.reality_config(x)
            # This isolated fixture alone permits the local HTTP echo endpoint.
            inbound["route"]["rules"].insert(0,{"ip_cidr":["127.0.0.1/32"],"port":[echo.server_port],"action":"route","outbound":"direct"})
            if proto=="snell":
                inbound["route"]["rules"].insert(0,{"ip_cidr":["127.0.0.1/32"],"network":"udp","action":"route","outbound":"direct"})
            m.apply_ad_rules(inbound, {"enabled": True, "record": True, "sources": {"fixture": ["ads.example"]}})
            outbound={"server":"127.0.0.1","server_port":x["port"],"tag":"proxy"}
            if proto=="snell":
                v=int(x["version"]);outbound.update(type="snell",version=4 if v==5 else v,psk=x["password"])
                if v==6:outbound["mode"]=x["mode"]
            elif proto=="hy2":outbound.update(type="hysteria2",password=x["password"],obfs={"type":"salamander","password":x["obfs"]},tls={"enabled":True,"server_name":"www.bing.com","certificate_path":str(d/"cert.pem")})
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
            for p in m.PROTO:
                try:
                    via_socks(mp[p]["local"], echo.server_port, host="ads.example")
                except (OSError, AssertionError, RuntimeError):
                    print(f"PASS: {p} blocked an ad by sniffed HTTP Host")
                else:
                    raise AssertionError(f"{p} accepted the advertising host")
                pending = {}
                records = [m.consume_ad_log(line, pending) for line in (d/(p+"-server.log")).read_text().splitlines()]
                assert [event for event in records if event] == [("ads.example", "sniffed")], (p, records)
                print(f"PASS: {p} recorded only the actual ad rejection")
            via_socks_udp(mp["snell"]["local"])
            print("PASS: Snell V5 server forwarded UDP over its TCP transport")
            if "--hopping" in sys.argv:
                test_hopping(d,mp["hy2"],echo.server_port)
                test_egress_policy(d)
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
def test_hopping(d, source, echo_port):
    # Run only on a dedicated CI VM. The namespace sends traffic through
    # the same nftables PREROUTING chain used on a VPS.
    def command(*args):
        subprocess.run(args,check=True)
    namespace="rkit-hy2-test"
    command("ip","netns","add",namespace)
    server=client=None
    try:
        command("ip","link","add","rkit-hy-host","type","veth","peer","name","rkit-hy-peer","netns",namespace)
        command("ip","addr","add","198.18.0.1/30","dev","rkit-hy-host")
        command("ip","link","set","rkit-hy-host","up")
        prefix=("ip","netns","exec",namespace)
        command(*prefix,"ip","addr","add","198.18.0.2/30","dev","rkit-hy-peer")
        command(*prefix,"ip","link","set","rkit-hy-peer","up")
        command(*prefix,"ip","link","set","lo","up")
        x=dict(source,listen="198.18.0.1",server="198.18.0.1",sni="www.bing.com",
               port=39180,hop=[39181,39182])
        config=m.hy2_config(x,d)
        config["route"]["rules"].insert(0,{"ip_cidr":["127.0.0.1/32"],"port":[echo_port],"action":"route","outbound":"direct"})
        m.ROOT=d
        m.write(m.meta("hy2"),m.jd(x))
        m.apply_hop()
        server=launch(d,"hy2-hop-server",config)
        pin=m.fingerprint(d/"cert.pem").replace(":","").lower()
        with patch.object(m,"certificate_pin",return_value=pin):
            exported=m.mihomo_node("hy2",x)
        assert exported["fingerprint"]==pin and not exported["skip-cert-verify"]
        low,high=map(int,exported["ports"].split("-"))
        for hop_port in (low,high):
            outbound={"type":"hysteria2","server":exported["server"],"server_port":hop_port,
                      "password":exported["password"],"obfs":{"type":"salamander","password":exported["obfs-password"]},
                      "tls":{"enabled":True,"server_name":exported["sni"],"certificate_path":str(d/"cert.pem")}}
            data={"inbounds":[{"type":"socks","listen":"198.18.0.2","listen_port":39183}],
                  "outbounds":[outbound]}
            client=launch(d,"hy2-hop-client",data,prefix)
            via_socks(39183,echo_port,"198.18.0.2")
            stop(client)
            client=None
        print("PASS: exported HY2 range endpoints traversed nftables to the pinned-certificate server")
    finally:
        if client:stop(client)
        if server:stop(server)
        try:m.apply_hop(remove=True)
        finally:command("ip","netns","delete",namespace)


def test_egress_policy(d):
    """Run both address families over actual HY2 inside the disposable runner."""
    import socketserver
    import struct

    ipv4 = "1.0.0.250"
    ipv6 = "2606:4700:4700::abcd"
    apple = "gspe1-ssl.ls.apple.com"
    other = "ordinary.example"
    v4_only = "only-v4.example"

    class DNS(socketserver.BaseRequestHandler):
        def handle(self):
            data, sock = self.request
            offset = 12
            labels = []
            while data[offset]:
                length = data[offset]
                labels.append(data[offset+1:offset+1+length].decode("ascii"))
                offset += length + 1
            qtype = struct.unpack_from("!H", data, offset + 1)[0]
            name = ".".join(labels)
            answer = b""
            if qtype == 1 or (qtype == 28 and name != v4_only):
                family, address = (socket.AF_INET, ipv4) if qtype == 1 else (socket.AF_INET6, ipv6)
                payload = socket.inet_pton(family, address)
                answer = struct.pack("!HHHIH", 0xc00c, qtype, 1, 60, len(payload)) + payload
            sock.sendto(data[:2] + struct.pack("!HHHHH", 0x8180, 1, bool(answer), 0, 0)
                        + data[12:offset+5] + answer, self.client_address)

    class HTTP(Handler):
        def do_GET(self):
            body = b"IPv6" if self.server.address_family == socket.AF_INET6 else b"IPv4"
            self.send_response(200)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

    class HTTP6(http.server.ThreadingHTTPServer):
        address_family = socket.AF_INET6

    with contextlib.ExitStack() as cleanup:
        for family, cidr in (("-4", ipv4+"/32"), ("-6", ipv6+"/128")):
            subprocess.run(["ip", family, "addr", "add", cidr, "dev", "lo"], check=True)
            cleanup.callback(subprocess.run, ["ip", family, "addr", "del", cidr, "dev", "lo"], check=True)
        v4 = http.server.ThreadingHTTPServer((ipv4, 0), HTTP)
        v6 = HTTP6((ipv6, v4.server_port), HTTP)
        dns = socketserver.UDPServer(("127.0.0.1", 0), DNS)
        for server in (v4, v6, dns):
            threading.Thread(target=server.serve_forever, daemon=True).start()
            cleanup.callback(server.server_close)
            cleanup.callback(server.shutdown)
        policy = {"local": m.parse_egress_rules(f"DOMAIN,{apple}\nDOMAIN,{v4_only}"), "sources": {}}
        hy_port = port(socket.SOCK_DGRAM)
        cfg = m.hy2_config({"port": hy_port, "listen": "127.0.0.1", "password": "fixture"}, d, policy)
        m.apply_ad_rules(cfg, {"enabled": True, "record": True, "sources": {
            "fixture": ["ads.example", "+.tracking.example"]}}, policy)
        cfg["dns"]["servers"] = [{"type": "udp", "tag": "system", "server": "127.0.0.1", "server_port": dns.server_address[1]}]
        server = launch(d, "egress-server", cfg)
        cleanup.callback(stop, server)
        local = port()
        client = launch(d, "egress-client", {
            "inbounds": [{"type": "socks", "listen": "127.0.0.1", "listen_port": local}],
            "outbounds": [{"type": "hysteria2", "server": "127.0.0.1", "server_port": hy_port,
                           "password": "fixture",
                           "tls": {"enabled": True, "server_name": "www.bing.com",
                                   "certificate_path": str(d/"cert.pem")}}]})
        cleanup.callback(stop, client)

        def request(name, host=None):
            headers = ["-H", "Host: " + host] if host else []
            return subprocess.run(["curl", "-q", "--noproxy", "", "--socks5-hostname", f"127.0.0.1:{local}",
                                   *headers,
                                   "-fsS", "--max-time", "20", f"http://{name}:{v4.server_port}/pep/gcc"],
                                  capture_output=True, text=True)

        try:
            hit = request(apple)
            miss = request(other)
            failed = request(v4_only)
            literal = request(f"[{ipv6}]")
            hidden_ad = request(ipv4, "ads.example")
            assert (hit.returncode, hit.stdout) == (0, "IPv6"), (hit.stderr, hit.stdout)
            assert (miss.returncode, miss.stdout) == (0, "IPv4"), (miss.stderr, miss.stdout)
            assert failed.returncode, "A-only whitelisted name used the wrong exit"
            assert literal.returncode, "Unlisted IPv6 literal used the IPv6 exit"
            assert request(f"[{ipv6}]", apple).returncode, "Sniffing bypassed the IPv6 address whitelist"
            assert request("ads.example").returncode, "Proxy accepted a listed advertising hostname"
            assert request("cdn.tracking.example").returncode, "Proxy accepted a listed advertising suffix"
            assert hidden_ad.returncode, "The HTTP Host in an IP request bypassed blocking"
            assert request(ipv4).stdout == "IPv4", "The shared IPv4 address was blocked"
            pending = {}
            recorded = {m.consume_ad_log(line, pending)
                        for line in (d/"egress-server.log").read_text().splitlines()}
            assert ("ads.example", "supplied") in recorded
            assert ("ads.example", "sniffed") in recorded
            assert ("cdn.tracking.example", "supplied") in recorded
        except Exception:
            for name in ("egress-server", "egress-client"):
                print((d/(name+".log")).read_text(), file=sys.stderr)
            raise
        print("PASS: Apple GCC hostname used IPv6, other name used IPv4, and strict rejects held over real HY2")
        print("PASS: ad hostname and sniffed HTTP Host blocked while shared IPv4 stayed reachable")


if __name__=="__main__":main()
