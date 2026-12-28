#!/usr/bin/env python3
# SHV-PROXY MANAGER
# 独立实现：统一管理 Snell / Hysteria 2 / Xray VLESS REALITY。
# Upstream protocol binaries remain separate; no external installer is executed.
import argparse
import configparser
import contextlib
import fcntl
import hashlib
import ipaddress
import json
import os
import platform
import re
import secrets
import shutil
import socket
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.parse
import urllib.request
import uuid
import zipfile
from pathlib import Path

VERSION = "1.0.0"
REPO = "LitchiCherry/Snell-hy2-vless-reality"
LOCK = {'mirror_tag': 'cores-2026-12-28',
 'assets': [{'protocol': 'hy2',
             'arch': '386',
             'version': '2.14.1',
             'name': 'hysteria-linux-386',
             'sha256': '1e3a843c2ce629f884a7d4ba4f734afcf8f92be3822b9f055de14071ebc6c1c4',
             'url': 'https://github.com/HyNetworks/hysteria/releases/download/app/v2.14.1/hysteria-linux-386',
             'mirror': True},
            {'protocol': 'hy2',
             'arch': 'amd64',
             'version': '2.14.1',
             'name': 'hysteria-linux-amd64',
             'sha256': '365d2ad2c8c3c5318930ed85f9ed2c204154af4159da327d44253f66fc200115',
             'url': 'https://github.com/HyNetworks/hysteria/releases/download/app/v2.14.1/hysteria-linux-amd64',
             'mirror': True},
            {'protocol': 'hy2',
             'arch': 'arm64',
             'version': '2.14.1',
             'name': 'hysteria-linux-arm64',
             'sha256': '01dc94b66fbe0b59e8ccfcc9884bf86436f705aa85d5ad91b41e4392edc2ac18',
             'url': 'https://github.com/HyNetworks/hysteria/releases/download/app/v2.14.1/hysteria-linux-arm64',
             'mirror': True},
            {'protocol': 'hy2',
             'arch': 'armv7',
             'version': '2.14.1',
             'name': 'hysteria-linux-arm',
             'sha256': '9bf65ae191a76abac803020cf6921c0e8d1d9207831dbd2fc326c432c78ab0c8',
             'url': 'https://github.com/HyNetworks/hysteria/releases/download/app/v2.14.1/hysteria-linux-arm',
             'mirror': True},
            {'protocol': 'reality',
             'arch': '386',
             'version': '26.12.22',
             'name': 'Xray-linux-32.zip',
             'sha256': '7278989980b02dabd7935bfa43de8a970b5f3cd5695df80b69dbf20953bdb774',
             'url': 'https://github.com/XTLS/Xray-core/releases/download/v26.12.22/Xray-linux-32.zip',
             'mirror': True},
            {'protocol': 'reality',
             'arch': 'amd64',
             'version': '26.12.22',
             'name': 'Xray-linux-64.zip',
             'sha256': '70d9c5eaee8950b117c1a00ee118ae1e65d3bfd4217c7447a4b37b0cb9d7d34e',
             'url': 'https://github.com/XTLS/Xray-core/releases/download/v26.12.22/Xray-linux-64.zip',
             'mirror': True},
            {'protocol': 'reality',
             'arch': 'arm64',
             'version': '26.12.22',
             'name': 'Xray-linux-arm64-v8a.zip',
             'sha256': '8285bb6947cd549abdee391ec022860bdf1230a410b4fc57bd2ecbedbe9c4bd6',
             'url': 'https://github.com/XTLS/Xray-core/releases/download/v26.12.22/Xray-linux-arm64-v8a.zip',
             'mirror': True},
            {'protocol': 'reality',
             'arch': 'armv7',
             'version': '26.12.22',
             'name': 'Xray-linux-arm32-v7a.zip',
             'sha256': 'e3cc6a228c80c19083cb5a4499d84c060bfa27f8273af22ef88a74ca0aa3cfe6',
             'url': 'https://github.com/XTLS/Xray-core/releases/download/v26.12.22/Xray-linux-arm32-v7a.zip',
             'mirror': True},
            {'protocol': 'snell',
             'arch': '386',
             'version': '4.1.1',
             'name': 'snell-server-v4.1.1-linux-i386.zip',
             'sha256': '09579fceebf69ff291453b8e252a9f74c7ca82246ec8572a6e2376008df25ae1',
             'url': 'https://dl.nssurge.com/snell/snell-server-v4.1.1-linux-i386.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'amd64',
             'version': '4.1.1',
             'name': 'snell-server-v4.1.1-linux-amd64.zip',
             'sha256': 'cc2271b79c7506888b34e651e8741b3aa7fc7d5f60aa65ef8bb096f3313a193b',
             'url': 'https://dl.nssurge.com/snell/snell-server-v4.1.1-linux-amd64.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'arm64',
             'version': '4.1.1',
             'name': 'snell-server-v4.1.1-linux-aarch64.zip',
             'sha256': '38d4cdc03dcdb3608af8594df83e1795265167fafc5d802f815148908902d758',
             'url': 'https://dl.nssurge.com/snell/snell-server-v4.1.1-linux-aarch64.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'armv7',
             'version': '4.1.1',
             'name': 'snell-server-v4.1.1-linux-armv7l.zip',
             'sha256': 'd00b98ed803be4039f0f0630b810932cd3d3d87ee3e6ed224106fdc63347d8e6',
             'url': 'https://dl.nssurge.com/snell/snell-server-v4.1.1-linux-armv7l.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': '386',
             'version': '5.0.1',
             'name': 'snell-server-v5.0.1-linux-i386.zip',
             'sha256': '6a3e30928315427d6f747f26408d0f74eb88f460344d0e1fcb3f7c32c708a09d',
             'url': 'https://dl.nssurge.com/snell/snell-server-v5.0.1-linux-i386.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'amd64',
             'version': '5.0.1',
             'name': 'snell-server-v5.0.1-linux-amd64.zip',
             'sha256': '9bea1c2b9e35b73b31634856c04d18c393072b9e5dcde6a32781d8b8f908c539',
             'url': 'https://dl.nssurge.com/snell/snell-server-v5.0.1-linux-amd64.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'arm64',
             'version': '5.0.1',
             'name': 'snell-server-v5.0.1-linux-aarch64.zip',
             'sha256': '2f178bf5ac468ce1a130454efa40a0603fbbe4e47ecc4880a989f4abc7f824cf',
             'url': 'https://dl.nssurge.com/snell/snell-server-v5.0.1-linux-aarch64.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'armv7',
             'version': '5.0.1',
             'name': 'snell-server-v5.0.1-linux-armv7l.zip',
             'sha256': '14489f3e857569c8835dd3598b7ea6bca5371d4290ac7cf0f6c8dfb3381c1fb2',
             'url': 'https://dl.nssurge.com/snell/snell-server-v5.0.1-linux-armv7l.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': '386',
             'version': '6.0.0',
             'name': 'snell-server-v6.0.0-linux-i386.zip',
             'sha256': '67060ef79ac4ef0bb64c520302396620b3a06f8f6d5ceb450be283e4fa749335',
             'url': 'https://dl.nssurge.com/snell/snell-server-v6.0.0-linux-i386.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'amd64',
             'version': '6.0.0',
             'name': 'snell-server-v6.0.0-linux-amd64.zip',
             'sha256': '8a9c4463ca87cfa5eaa37c6af0d37ab93ea275aa12391985bb2a375ca3abd7f2',
             'url': 'https://dl.nssurge.com/snell/snell-server-v6.0.0-linux-amd64.zip',
             'mirror': False},
            {'protocol': 'snell',
             'arch': 'arm64',
             'version': '6.0.0',
             'name': 'snell-server-v6.0.0-linux-aarch64.zip',
             'sha256': 'a0b2915cbc77dc3baf8fa069e741c20808d8a10c3a8a93e709a0a580645c3bd7',
             'url': 'https://dl.nssurge.com/snell/snell-server-v6.0.0-linux-aarch64.zip',
             'mirror': False}],
 'sources': [{'name': 'Xray-core-source-cb0b20e.tar.gz',
              'url': 'https://codeload.github.com/XTLS/Xray-core/tar.gz/cb0b20ee851d7fd68a903756b0c6ae3cd6486349',
              'sha256': 'a55f21461fa9846cdd365be2664b1a575d72c1b0c9d5c0c386e799bda6cf99cd',
              'license': 'MPL-2.0'},
             {'name': 'Hysteria-source-9e09913.tar.gz',
              'url': 'https://codeload.github.com/HyNetworks/hysteria/tar.gz/9e099131c474a699d2c310bab676d0d717c497f0',
              'sha256': '4c955a88d9d6b536a8c88d879b7a3c109da93ca5af1f59ff866e4d118a797f1a',
              'license': 'MIT'}]}
ROOT = Path("/etc/shv-proxy")
BIN = Path("/usr/local/lib/shv-proxy")
CACHE = Path("/var/cache/shv-proxy")
BACKUP = Path("/var/backups/shv-proxy")
UNIT = Path("/etc/systemd/system")
SHORTCUT = Path("/usr/local/sbin/shv-proxy")
PROTO = {"snell": "Snell", "hy2": "Hysteria2", "reality": "VLESS REALITY (Vision)"}
BINNAME = {"snell": "snell-server", "hy2": "hysteria", "reality": "xray"}
LEGACY = {
    "snell": ("snell.service", Path("/etc/snell/snell-server.conf"), Path("/usr/local/bin/snell-server")),
    "hy2": ("hysteria-server.service", Path("/etc/hysteria/config.yaml"), Path("/usr/local/bin/hysteria")),
    "reality": ("xray.service", Path("/etc/v2ray-agent/xray/conf"), Path("/etc/v2ray-agent/xray/xray"))
}
ARCH = {"x86_64":"amd64","amd64":"amd64","aarch64":"arm64","arm64":"arm64",
        "i386":"386","i686":"386","armv7l":"armv7"}
ASSET_DIR = Path(os.environ["SHV_ASSET_DIR"]) if os.environ.get("SHV_ASSET_DIR") else None

class Failure(Exception): pass

def run(args, check=True, capture=True, timeout=45):
    try:
        p = subprocess.run([str(a) for a in args], check=False, text=True,
                           stdout=subprocess.PIPE if capture else None,
                           stderr=subprocess.PIPE if capture else None, timeout=timeout)
    except (OSError, subprocess.TimeoutExpired) as e:
        raise Failure(f"命令无法执行或超时: {Path(str(args[0])).name}") from e
    if check and p.returncode:
        # No command arguments or config/private key in errors.
        raise Failure(f"{Path(str(args[0])).name} 执行失败（退出码 {p.returncode}）")
    return p

def need(*cmds):
    missing = [c for c in cmds if not shutil.which(c)]
    if missing:
        raise Failure("缺少系统依赖：" + ", ".join(missing) + "。请用发行版包管理器安装后重试。")

def root_required():
    if os.geteuid() != 0: raise Failure("请以 root 或 sudo 执行。")
    if platform.system() != "Linux" or not Path("/run/systemd/system").is_dir():
        raise Failure("仅支持使用 systemd 的 Linux 主机。")
    need("systemctl", "ss")
    if platform.machine() not in ARCH: raise Failure("不支持此 CPU 架构。")

def mkdir(p): p.mkdir(parents=True, exist_ok=True, mode=0o700)
def write(p, data, mode=0o600):
    mkdir(p.parent)
    fd, name = tempfile.mkstemp(prefix=".shv-", dir=p.parent)
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data.encode() if isinstance(data, str) else data)
            f.flush(); os.fsync(f.fileno())
        os.chmod(name, mode)
        os.replace(name, p)
    finally:
        if os.path.exists(name): os.unlink(name)

def copy(p, dest, mode=0o600):
    mkdir(dest.parent)
    fd, name = tempfile.mkstemp(prefix=".shv-", dir=dest.parent)
    os.close(fd)
    try:
        shutil.copyfile(p, name); os.chmod(name, mode)
        os.replace(name, dest)
    finally:
        if os.path.exists(name): os.unlink(name)

def jd(data): return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
def cfgdir(p): return ROOT / p
def bindir(p): return BIN / p
def conf(p): return cfgdir(p) / ("snell-server.conf" if p=="snell" else "config.json")
def meta(p): return cfgdir(p) / "meta.json"
def binary(p): return bindir(p) / BINNAME[p]
def service(p): return f"shv-{p}.service"
def unitpath(p): return UNIT / service(p)
def owned(p): return meta(p).is_file() and unitpath(p).is_file() and binary(p).is_file()

def is_active(unit):
    return run(["systemctl","is-active","--quiet",unit],check=False).returncode==0
def unit_exists(unit):
    r=run(["systemctl","show","-p","LoadState","--value",unit],check=False)
    return r.stdout.strip() not in ("", "not-found")
def ext(p):
    u,c,b = LEGACY[p]
    if c.exists():
        return u,c,b
    if p=="reality":
        for c,b in [(Path("/usr/local/etc/xray/config.json"),Path("/usr/local/bin/xray")),
                    (Path("/etc/xray/config.json"),Path("/usr/bin/xray"))]:
            if c.exists(): return "xray.service",c,b
    u,c,b=LEGACY[p]
    if unit_exists(u):return u,c,b
    return None

def prompt(s, default=None):
    suffix = f" [{default}]" if default is not None else ""
    return input(s+suffix+": ").strip() or (str(default) if default is not None else "")
def confirm(s): return prompt(s+" (输入 y 确认，默认取消)").lower()=="y"

def validate_port(s):
    try: n=int(s)
    except (TypeError, ValueError): raise Failure("端口必须是数字。")
    if not 1<=n<=65535: raise Failure("端口应在 1–65535 范围。")
    return n

def listening():
    # Numeric local address, parse from right to support IPv6 and wildcard addresses.
    lines=run(["ss","-H","-lntu"]).stdout.splitlines()
    used=set()
    for l in lines:
        cols=l.split()
        if len(cols)>=5:
            m=re.search(r":(\d+)$",cols[4])
            if m: used.add((cols[0].lower(),int(m.group(1))))
    return used
def configured_port(p):
    if not owned(p): return None
    try: return int(json.loads(meta(p).read_text())["port"])
    except (OSError, ValueError, KeyError): return None

def free_port(n, exclude=None, ignore_hop=False, used_ports=None):
    if n == exclude: return
    if any(port==n for _,port in (listening() if used_ports is None else used_ports)):
        raise Failure(f"端口 {n} 已被 TCP/UDP 服务占用。")
    for p in PROTO:
        if configured_port(p)==n: raise Failure(f"端口 {n} 已分配给 {PROTO[p]}（即使已停止）。")
    for legacy in ("snell","hy2","reality"):
        e=ext(legacy)
        if not e: continue
        _,c,_=e
        try:
            if c.is_file(): ts=c.read_text()
            elif c.is_dir(): ts="\n".join(f.read_text() for f in c.glob("*.json") if f.stat().st_size<2_000_000)
            else: continue
            if re.search(r'(?im)(?:^\s*listen\s*[:=]\s*[^\r\n]*:|"port"\s*:\s*|^\s*port\s*:\s*)'+str(n)+r'\b',ts):
                raise Failure(f"端口 {n} 出现在已有 {PROTO[legacy]} 配置中。")
        except OSError: pass
    # Prevent overlap with configured HY2 hopping range.
    if owned("hy2") and not ignore_hop:
        h=json.loads(meta("hy2").read_text()).get("hop")
        if h and h[0]<=n<=h[1]: raise Failure("端口与本脚本 HY2 跳跃范围重叠。")

def choose_port(default=None):
    if default is None:
        for _ in range(100):
            n=secrets.randbelow(50000)+10000
            try: free_port(n); default=n; break
            except Failure: continue
    p=validate_port(prompt("服务端口",default))
    free_port(p)
    return p

def host(s):
    s=s.strip().strip("[]")
    try: return str(ipaddress.ip_address(s))
    except ValueError:
        if not re.fullmatch(r"(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",s):
            raise Failure("请输入有效公网 IP 或域名。")
        return s.lower()

def endpoint(h,p): return f"[{h}]:{p}" if ":" in h else f"{h}:{p}"
def safe_secret(s, minlen=12, maxlen=255):
    if len(s)<minlen or len(s)>maxlen or any(c in s for c in "\r\n\x00"):
        raise Failure(f"密码长度须为 {minlen}–{maxlen} 字符，不允许换行。")
    return s
def secret_input(label):
    import getpass
    value=getpass.getpass(label+"（回车随机生成）: ")
    return safe_secret(value or secrets.token_urlsafe(24))

def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def asset(p,version,arch=None):
    arch=arch or ARCH.get(platform.machine())
    for a in LOCK["assets"]:
        if (a["protocol"],a["version"],a["arch"])==(p,version,arch): return a
    raise Failure(f"没有固定的 {p} {version} / {arch} 资源。")
def obtain(a):
    mkdir(CACHE)
    path=CACHE/a["name"]
    for local in ([ASSET_DIR/a["name"]] if ASSET_DIR else []) + [path]:
        if local.is_file():
            if sha(local)!=a["sha256"]:
                raise Failure(f"{local.name} SHA-256 校验失败；请删除损坏文件或更换正确文件。")
            return local
    # Open-source cores are fetched only from our versioned mirror. No silent
    # fallback to changing upstream scripts/releases. Proprietary Snell is fetched
    # only from its official versioned URL and cached, never redistributed.
    url=(f"https://github.com/{REPO}/releases/download/{LOCK['mirror_tag']}/{a['name']}"
         if a["mirror"] else a["url"])
    fd,n=tempfile.mkstemp(prefix=".asset-",dir=CACHE); os.close(fd); tmp=Path(n)
    try:
        print("下载固定资源："+a["name"],flush=True)
        try:
            with urllib.request.urlopen(url,timeout=45) as r, tmp.open("wb") as w:
                shutil.copyfileobj(r,w)
        except Exception as e:
            raise Failure("资源不可用。可将校验一致的文件放在 SHV_ASSET_DIR 目录后重试；不会改动现有节点。") from e
        if sha(tmp)!=a["sha256"]: raise Failure("下载资源 SHA-256 不匹配，已拒绝安装。")
        os.chmod(tmp,0o600); os.replace(tmp,path); return path
    finally:
        tmp.unlink(missing_ok=True)

def stage_binary(p,version,dest):
    a=asset(p,version); src=obtain(a); name=BINNAME[p]
    if src.suffix==".zip":
        with zipfile.ZipFile(src) as z:
            if name not in z.namelist(): raise Failure("压缩包缺少对应内核。")
            write(dest,z.read(name),0o755)
    else: copy(src,dest,0o755)
    if p=="snell":
        # ldd catches dynamic-library problems (v6 may need c-ares/libsodium).
        if shutil.which("ldd"):
            res=run(["ldd",dest],check=False)
            if "not found" in res.stdout: raise Failure("Snell 缺少动态库；Debian/Ubuntu 请检查 libc-ares2 和 libsodium23。")
    else: run([dest,"version"])
    return a

def version_select(p):
    if p=="snell":
        v=prompt("Snell 大版本 (4/5/6)",6)
        versions={"4":"4.1.1","5":"5.0.1","6":"6.0.0"}
        if v not in versions: raise Failure("无效版本")
        return versions[v]
    return "2.14.1" if p=="hy2" else "26.12.22"

def reality_key(b,private=None):
    r=run([b,"x25519"]+(["-i",private] if private else [])).stdout
    values={}
    for l in r.splitlines():
        if ":" in l:
            k,v=l.split(":",1);values[k.strip().lower().replace(" ","")]=v.strip()
    priv=values.get("privatekey") or private
    pub=values.get("password(publickey)") or values.get("publickey") or values.get("password")
    if not priv or not pub or not re.fullmatch(r"[A-Za-z0-9_-]{43}",pub) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",priv):
        raise Failure("无法识别 Xray x25519 密钥输出。")
    return priv,pub

def test_target(h,p):
    ctx=ssl.create_default_context()
    ctx.minimum_version=ssl.TLSVersion.TLSv1_3; ctx.set_alpn_protocols(["h2"])
    try:
        with socket.create_connection((h,p),timeout=8) as raw:
            with ctx.wrap_socket(raw,server_hostname=h) as s:
                if s.version()!="TLSv1.3" or s.selected_alpn_protocol()!="h2":
                    raise Failure("目标未同时支持 TLS 1.3 和 HTTP/2。")
    except (OSError,ssl.SSLError) as e:
        raise Failure("目标站 TLS 验证失败，不生成 REALITY 配置；请换站点。") from e

def snell_config(m):
    return ("[snell-server]\nlisten = 0.0.0.0:"+str(m["port"])+"\npsk = "+m["password"]+
            "\nipv6 = false\n"+("mode = "+m["mode"]+"\n" if m["version"].startswith("6.") and m["mode"]!="default" else ""))
def hy2_config(m, d):
    c={"listen":":"+str(m["port"]), "auth":{"type":"password","password":m["password"]},
       "tls":{"cert":str(d/"cert.pem"),"key":str(d/"key.pem")}}
    if m.get("obfs"): c["obfs"]={"type":"salamander","salamander":{"password":m["obfs"]}}
    return c
def reality_config(m):
    return {"log":{"loglevel":"warning"},"inbounds":[{"listen":"0.0.0.0","port":m["port"],"protocol":"vless",
            "settings":{"clients":[{"id":m["uuid"],"flow":"xtls-rprx-vision"}],"decryption":"none"},
            "streamSettings":{"network":"raw","security":"reality","realitySettings":{"show":False,
            "target":endpoint(m["target"],m["target_port"]),"xver":0,"serverNames":[m["sni"]],
            "privateKey":m["private"],"shortIds":[m["shortid"]]}}}],
            "outbounds":[{"protocol":"freedom","tag":"direct"}]}

def config_text(p,m,d):
    return snell_config(m) if p=="snell" else jd(hy2_config(m,d) if p=="hy2" else reality_config(m))
def make_cert(d,sni):
    need("openssl")
    try: ipaddress.ip_address(sni); san="IP:"+sni
    except ValueError: san="DNS:"+sni
    with tempfile.TemporaryDirectory(dir=d) as t:
        t=Path(t); cert=t/"cert.pem"; key=t/"key.pem"
        run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:P-256",
             "-sha256","-nodes","-days","825","-subj","/CN="+sni,"-addext","subjectAltName="+san,
             "-keyout",key,"-out",cert])
        copy(cert,d/"cert.pem"); copy(key,d/"key.pem")
def fingerprint(p):
    out=run(["openssl","x509","-noout","-fingerprint","-sha256","-in",p]).stdout
    v=out.strip().split("=",1)[-1]
    if not re.fullmatch(r"(?:[0-9A-Fa-f]{2}:){31}[0-9A-Fa-f]{2}",v): raise Failure("无法读取证书指纹")
    return v

def service_text(p):
    b,c=binary(p),conf(p)
    cmd={"snell":f"{b} -c {c}","hy2":f"{b} server --disable-update-check -c {c}",
         "reality":f"{b} run -config {c}"}[p]
    hop=""
    if p=="hy2":
        hop=f"ExecStartPre={SHORTCUT} --apply-hopping\nExecStopPost={SHORTCUT} --remove-hopping\n"
    return ("[Unit]\nDescription=SHV "+PROTO[p]+"\nAfter=network-online.target\nWants=network-online.target\n"
            "[Service]\nType=simple\nUser=root\nUMask=0077\nNoNewPrivileges=true\n"
            "LimitNOFILE=65536\nRestart=on-failure\nRestartSec=3\n"+hop+
            f"ExecStart={cmd}\n[Install]\nWantedBy=multi-user.target\n")
def verify_config(p,b,c):
    if p=="reality": run([b,"run","-test","-config",c])
    elif p=="hy2":
        data=json.loads(c.read_text())
        run(["openssl","x509","-in",data["tls"]["cert"],"-noout"])
        run(["openssl","pkey","-in",data["tls"]["key"],"-noout"])
    else:
        cp=configparser.ConfigParser(interpolation=None);cp.read(c)
        if not cp.has_option("snell-server","psk") or not cp.has_option("snell-server","listen"):
            raise Failure("Snell 配置缺少必要字段。")
def start_check(p,u=None):
    u=u or service(p)
    run(["systemctl","restart",u]);time.sleep(2)
    if not is_active(u): raise Failure(f"{u} 未正常启动；查看 journalctl -u {u}。")
    if owned(p):
        m=json.loads(meta(p).read_text())
        wanted="udp" if p=="hy2" else "tcp"
        if (wanted,m["port"]) not in listening():
            raise Failure(f"服务运行但未发现 {wanted.upper()} 监听端口 {m['port']}。")
def save_snapshot(p):
    if not owned(p): raise Failure("该服务未由本脚本管理。")
    d=BACKUP/p/(time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3)); mkdir(d)
    shutil.copytree(cfgdir(p),d/"config",copy_function=shutil.copy2)
    copy(binary(p),d/"core",0o700);copy(unitpath(p),d/"service")
    return d
def restore_snapshot(p,d,was_active=True):
    if not (d/"config"/"meta.json").is_file() or not (d/"core").is_file(): raise Failure("备份不完整。")
    for f in (d/"config").iterdir():
        if f.is_file() and not f.is_symlink(): copy(f,cfgdir(p)/f.name,0o600)
    copy(d/"core",binary(p),0o755); copy(d/"service",unitpath(p),0o644)
    run(["systemctl","daemon-reload"])
    if was_active: start_check(p)
    else: run(["systemctl","stop",service(p)],check=False)

def collect(p,b,version):
    m={"version":version,"port":choose_port(),"server":host(prompt("客户端连接地址（填写本机公网 IP 或自有域名）"))}
    if p in ("snell","hy2"): m["password"]=secret_input("认证密码")
    if p=="snell":
        if not re.fullmatch(r"[A-Za-z0-9_-]{12,255}",m["password"]):raise Failure("Snell PSK 要求字母数字、下划线或短横线。")
        m["mode"]="default"
        if version.startswith("6."):
            choice=prompt("模式：1 默认加密；2 unshaped 加密",1)
            if choice not in ("1","2"): raise Failure("不支持明文 unsafe-raw 模式。")
            m["mode"]="unshaped" if choice=="2" else "default"
    elif p=="hy2":
        m["sni"]=m["server"]
        m["obfs"]=secret_input("可选 Salamander 密码") if confirm("是否单独开启 Salamander") else None
        m["hop"]=None
    else:
        m["target"]=host(prompt("REALITY 目标站点（不是你的自有域名）","www.debian.org"))
        m["target_port"]=validate_port(prompt("目标 TLS 端口",443));m["sni"]=m["target"]
        test_target(m["target"],m["target_port"])
        m["private"],m["public"]=reality_key(b)
        m["uuid"]=str(uuid.uuid4());m["shortid"]=secrets.token_hex(8)
    return m
def install_shortcut():
    if SHORTCUT.exists():
        if SHORTCUT.is_symlink() or "# SHV-PROXY MANAGER" not in SHORTCUT.read_text(errors="ignore")[:300]:
            raise Failure(f"{SHORTCUT} 被其他程序占用。")
    source=Path(__file__).resolve()
    if source != SHORTCUT: copy(source,SHORTCUT,0o755)

def new_install(p):
    if owned(p): raise Failure("已安装，请选择修改或升级。")
    if ext(p): raise Failure("检测到外部已有服务，本脚本不会覆盖。可通过现有服务管理菜单查看及启停。")
    if any(x.exists() for x in (cfgdir(p),bindir(p),unitpath(p))):
        raise Failure("检测到残留文件，为保护数据不覆盖，请人工核查。")
    version=version_select(p)
    if p=="hy2": need("openssl")
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)/BINNAME[p];stage_binary(p,version,tmp)
        m=collect(p,tmp,version)
        if not confirm(f"安装 {PROTO[p]} {version} 到端口 {m['port']}？"): return
        free_port(m["port"])
        install_shortcut()
        try:
            mkdir(cfgdir(p));mkdir(bindir(p));copy(tmp,binary(p),0o755)
            if p=="hy2": make_cert(cfgdir(p),m["sni"])
            write(meta(p),jd(m));write(conf(p),config_text(p,m,cfgdir(p)))
            verify_config(p,binary(p),conf(p))
            write(unitpath(p),service_text(p),0o644)
            run(["systemctl","daemon-reload"]);start_check(p)
            run(["systemctl","enable",service(p)])
        except Exception:
            run(["systemctl","disable","--now",service(p)],check=False)
            unitpath(p).unlink(missing_ok=True)
            shutil.rmtree(cfgdir(p),ignore_errors=True);shutil.rmtree(bindir(p),ignore_errors=True)
            run(["systemctl","daemon-reload"],check=False)
            raise
    print("安装完成。云安全组/现有防火墙需仅放行本节点所用端口；本脚本未关闭防火墙。")
    show(p)

def modify(p):
    if not owned(p): raise Failure("外部安装不自动重写配置。")
    m=json.loads(meta(p).read_text());old=m.copy()
    print("1. 修改监听端口\n2. 修改认证凭据\n3. 修改客户端连接地址\n4. 协议专属设置\n0. 返回")
    k=prompt("请选择")
    if k=="1":
        n=validate_port(prompt("新端口",m["port"]));free_port(n,exclude=m["port"]);m["port"]=n
    elif k=="2":
        if p=="reality": m["uuid"]=str(uuid.UUID(prompt("新 UUID",str(uuid.uuid4()))))
        else:
            m["password"]=secret_input("新密码")
            if p=="snell" and not re.fullmatch(r"[A-Za-z0-9_-]{12,255}",m["password"]):raise Failure("Snell PSK 格式无效")
    elif k=="3": m["server"]=host(prompt("客户端地址",m["server"]))
    elif k=="4":
        if p=="snell":
            if not m["version"].startswith("6."): raise Failure("该模式设置仅适用于 Snell v6。")
            m["mode"]=prompt("default / unshaped",m["mode"])
            if m["mode"] not in ("default","unshaped"): raise Failure("模式无效。")
        elif p=="hy2":
            m["obfs"]=secret_input("新 Salamander 密码") if confirm("启用 Salamander") else None
        else:
            m["target"]=host(prompt("目标站",m["target"]));m["sni"]=m["target"]
            m["target_port"]=validate_port(prompt("目标端口",m["target_port"]))
            test_target(m["target"],m["target_port"])
    else: return
    if m==old or not confirm("保存并应用该协议修改？"): return
    b=save_snapshot(p);was=is_active(service(p))
    try:
        write(meta(p),jd(m));write(conf(p),config_text(p,m,cfgdir(p)))
        verify_config(p,binary(p),conf(p))
        if was:start_check(p)
    except Exception:
        restore_snapshot(p,b,was);raise
    show(p)
def update(p):
    if not owned(p): raise Failure("外部安装不自动替换内核。")
    m=json.loads(meta(p).read_text());v=version_select(p)
    if not confirm(f"将 {PROTO[p]} {m['version']} 切换/更新至固定版本 {v}？"):return
    with tempfile.TemporaryDirectory() as t:
        tb=Path(t)/BINNAME[p];stage_binary(p,v,tb)
        b=save_snapshot(p);was=is_active(service(p))
        try:
            m["version"]=v
            if p=="snell":
                if not v.startswith("6."): m["mode"]="default"
            write(meta(p),jd(m));write(conf(p),config_text(p,m,cfgdir(p)))
            verify_config(p,tb,conf(p))
            copy(tb,binary(p),0o755)
            if was:start_check(p)
        except Exception:
            restore_snapshot(p,b,was);raise
    print("内核更新完成，原版本和配置已备份。")

def legacy_snell_meta():
    u,c,b=LEGACY["snell"]
    if not c.is_file() or not b.is_file(): raise Failure("旧 Snell 路径不符合已核对的上游脚本。")
    cp=configparser.ConfigParser(interpolation=None);cp.read(c); s=cp["snell-server"]
    r=run([b,"--version"],check=False)
    v=(r.stdout or "")+(r.stderr or "")
    if not re.search(r"\b[456]\.\d+\.\d+",v):
        r=run([b,"-v"],check=False);v+=r.stdout+(r.stderr or "")
    ver=re.search(r"\b[456]\.\d+\.\d+",v)
    port=int(s["listen"].rsplit(":",1)[-1]);return {"port":port,"version":ver.group() if ver else "未知","password":s["psk"],"mode":s.get("mode","default")}
def legacy_snell_layout():
    u,c,b=LEGACY["snell"]; m=legacy_snell_meta()
    if c.is_symlink() or b.is_symlink():raise Failure("发现符号链接，不自动修改旧安装。")
    unit=run(["systemctl","cat",u],check=False).stdout
    if str(b) not in unit or str(c) not in unit:raise Failure("旧服务的启动参数与已知脚本不符。")
    return u,c,b,m

def legacy_snell_backup():
    u,c,b,m=legacy_snell_layout()
    d=BACKUP/"legacy-snell"/(time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3));mkdir(d)
    copy(c,d/"snell-server.conf");copy(b,d/"snell-server",0o700)
    return d

def legacy_snell_modify():
    u,c,b,m=legacy_snell_layout()
    # Only edit existing keys, preserve other options/comments and the service.
    text=c.read_text()
    cp=configparser.ConfigParser(interpolation=None);cp.read_string(text)
    if not re.fullmatch(r"0\.0\.0\.0:\d+",cp["snell-server"]["listen"]):raise Failure("存在复杂监听地址，不自动修改旧配置。")
    k=prompt("1 修改端口  2 修改 PSK  0 返回")
    if k=="1":
        n=validate_port(prompt("新端口",m["port"]));free_port(n,exclude=m["port"])
        text,count=re.subn(r"(?m)^([ \t]*listen[ \t]*=[ \t]*)0\.0\.0\.0:\d+[ \t]*$",lambda a:a[1]+"0.0.0.0:"+str(n),text)
    elif k=="2":
        pw=secret_input("新 PSK")
        if not re.fullmatch(r"[A-Za-z0-9_-]{12,255}",pw):raise Failure("旧 Snell 的 PSK 请输入字母数字、下划线或短横线。")
        text,count=re.subn(r"(?m)^([ \t]*psk[ \t]*=[ \t]*)[^\r\n]+$",lambda a:a[1]+pw,text)
    else:return
    if count!=1:raise Failure("未找到唯一配置项，拒绝修改。")
    if not confirm("保存旧 Snell 配置且仅重启 Snell？"):return
    d=legacy_snell_backup();was=is_active(u)
    try:
        write(c,text)
        if was:start_check("snell",u)
    except Exception:
        copy(d/"snell-server.conf",c)
        if was:start_check("snell",u)
        raise
    print("旧 Snell 已修改，其他协议未动。")

def legacy_snell_update():
    u,c,b,m=legacy_snell_layout();v=version_select("snell")
    if not v.startswith("6.") and re.search(r"(?m)^\s*mode\s*=",c.read_text()):raise Failure("配置含 v6 专属 mode，不能直接降级。")
    if not confirm(f"保留 {c}，只替换旧版 Snell 内核至 {v}？"):return
    with tempfile.TemporaryDirectory() as t:
        tb=Path(t)/"snell-server";stage_binary("snell",v,tb)
        d=legacy_snell_backup();was=is_active(u)
        try:
            copy(tb,b,0o755)
            if was:start_check("snell",u)
        except Exception:
            copy(d/"snell-server",b,0o755)
            if was:start_check("snell",u)
            raise
    print("旧 Snell 内核已更新，配置原样保留。备份："+str(d))

def show(p):
    if not owned(p):
        e=ext(p)
        if e:
            if p=="snell":
                m=legacy_snell_meta(); print("外部 Snell：",m["version"],"端口",m["port"])
                if confirm("显示完整节点凭据？"):
                    srv=host(prompt("客户端公网地址"));m["server"]=srv;print_client(p,m)
            else: print(f"检测到外部 {PROTO[p]}：{e[0]}，配置 {e[1]}。保留原管理方式，不读取或覆盖私钥。")
        else: print("未安装。")
        return
    m=json.loads(meta(p).read_text())
    print_client(p,m)

def print_client(p,m):
    h=m["server"];port=m["port"];qp=urllib.parse.urlencode
    if p=="snell":
        version=m["version"].split(".")[0]
        if not version.isdigit(): version=prompt("请输入实际 Snell 大版本(4/5/6)")
        if version not in ("4","5","6"): raise Failure("版本未知，拒绝生成错误配置。")
        mode=", mode = "+m["mode"] if version=="6" and m["mode"]!="default" else ""
        print(f"Snell = snell, {h}, {port}, psk = {m['password']}, version = {version}{mode}")
        return
    if p=="hy2":
        pin=fingerprint(cfgdir(p)/"cert.pem")
        q={"sni":m["sni"],"insecure":"1","pinSHA256":pin}
        if m.get("obfs"):q.update({"obfs":"salamander","obfs-password":m["obfs"]})
        dest=endpoint(h,port)
        if m.get("hop"):dest=endpoint(h,f"{m['hop'][0]}-{m['hop'][1]}")
        print("hysteria2://"+urllib.parse.quote(m["password"],safe="")+"@"+dest+"?"+qp(q)+"#HY2")
        print("证书 SHA-256（用于验证，不建议关闭验证后不设指纹）："+pin)
        clash={"name":"HY2","type":"hysteria2","server":h,"port":port,"password":m["password"],"sni":m["sni"],
               "skip-cert-verify":True,"fingerprint":pin}
        if m.get("hop"):clash["ports"]=f"{m['hop'][0]}-{m['hop'][1]}"
        if m.get("obfs"):clash.update({"obfs":"salamander","obfs-password":m["obfs"]})
        print(jd({"proxies":[clash]}))
    else:
        q={"type":"tcp","security":"reality","flow":"xtls-rprx-vision","encryption":"none","sni":m["sni"],
           "fp":"chrome","pbk":m["public"],"sid":m["shortid"]}
        print(f"vless://{m['uuid']}@{endpoint(h,port)}?{qp(q)}#REALITY")
        print(jd({"proxies":[{"name":"REALITY","type":"vless","server":h,"port":port,"uuid":m["uuid"],
                 "network":"tcp","tls":True,"flow":"xtls-rprx-vision","servername":m["sni"],
                 "client-fingerprint":"chrome","reality-opts":{"public-key":m["public"],"short-id":m["shortid"]}}]}))

def hopping_rules(m):
    h=m.get("hop")
    if not h:return None
    lo,hi=h;return f"table inet shv_hy2 {{ chain prerouting {{ type nat hook prerouting priority dstnat; policy accept; udp dport {lo}-{hi} redirect to :{m['port']}; }} }}\n"
def apply_hop(remove=False):
    # Only the precisely named table owned by this manager may be touched.
    if not meta("hy2").exists():return
    m=json.loads(meta("hy2").read_text())
    if not m.get("hop") and not m.get("hop_owned"):return
    need("nft")
    exists=run(["nft","list","table","inet","shv_hy2"],check=False).returncode==0
    if exists and not m.get("hop_owned"):raise Failure("nft 表 shv_hy2 已被其他服务使用。")
    rules=("delete table inet shv_hy2\n" if exists else "") + (hopping_rules(m) or "" if not remove else "")
    if not rules:return
    with tempfile.NamedTemporaryFile(mode="w",delete=False) as f:f.write(rules);path=f.name
    try:
        run(["nft","-c","-f",path]);run(["nft","-f",path])
    finally:os.unlink(path)
def set_hopping():
    p="hy2"
    if not owned(p):raise Failure("需要脚本管理的 HY2。")
    need("nft");m=json.loads(meta(p).read_text());old=m.copy()
    if confirm("开启 HY2 端口跳跃？"):
        lo=validate_port(prompt("起始端口"));hi=validate_port(prompt("结束端口"))
        if lo>hi or hi-lo>1000:raise Failure("端口区间错误或跨度超过 1000。")
        if lo<=m["port"]<=hi:raise Failure("跳跃范围不能包含主端口。")
        used_ports=listening()
        for n in range(lo,hi+1):free_port(n,ignore_hop=True,used_ports=used_ports)
        if run(["nft","list","table","inet","shv_hy2"],check=False).returncode==0 and not m.get("hop_owned"):raise Failure("存在同名 nft 表，不覆盖。")
        m["hop"]=[lo,hi];m["hop_owned"]=True
    elif m.get("hop"):m["hop"]=None
    else:return
    if not confirm("只修改独立 nft 表 inet shv_hy2（不改过滤规则）？"):return
    b=save_snapshot(p);was=is_active(service(p))
    try:
        # Stop first so old rules are removed by the old metadata.
        if was:run(["systemctl","stop",service(p)])
        else:apply_hop(remove=True)
        write(meta(p),jd(m))
        if was:start_check(p)
    except Exception:
        restore_snapshot(p,b,was);raise
    print("端口跳跃配置已保存。请按需单独开放对应 UDP 端口。")

def uninstall(p):
    if not owned(p):raise Failure("拒绝卸载外部服务。")
    if not confirm(f"卸载 {PROTO[p]}（会先备份，只删除本脚本管理的文件）？"):return
    b=save_snapshot(p)
    run(["systemctl","disable","--now",service(p)])
    if p=="hy2":apply_hop(remove=True)
    unitpath(p).unlink(missing_ok=True);run(["systemctl","daemon-reload"])
    shutil.rmtree(cfgdir(p));shutil.rmtree(bindir(p))
    print("已卸载；备份保留："+str(b))

def status():
    for p in PROTO:
        if owned(p):
            m=json.loads(meta(p).read_text());print(f"{PROTO[p]} | 本脚本 | {m['version']} | {m['port']} | {'运行' if is_active(service(p)) else '停止'}")
        elif ext(p):
            u,c,b=ext(p);print(f"{PROTO[p]} | 外部既有服务 | {u} | {'运行' if is_active(u) else '停止'}")
        else: print(PROTO[p]+" | 未安装")
def action(p):
    e=ext(p);u=service(p) if owned(p) else e[0] if e else None
    if not u:raise Failure("未安装。")
    k=prompt("1 启动  2 停止  3 重启  4 状态  5 日志  0 返回")
    cmd={"1":"start","2":"stop","3":"restart"}
    if k in cmd and confirm(cmd[k]+" "+u):
        run(["systemctl",cmd[k],u])
        if k in ("1","3") and not is_active(u):raise Failure("启动失败，查看日志。")
    elif k=="4":run(["systemctl","status","--no-pager",u],check=False,capture=False)
    elif k=="5":run(["journalctl","-u",u,"-n","80","--no-pager"],check=False,capture=False)
def restore_menu(p):
    if not owned(p):raise Failure("只恢复已由本脚本管理的节点，先安装同协议后再恢复。")
    root=BACKUP/p
    choices=sorted((d for d in root.iterdir() if d.is_dir()),reverse=True) if root.is_dir() else []
    if not choices:raise Failure("没有备份。")
    for i,d in enumerate(choices,1):print(i,d.name)
    k=int(prompt("编号（0 返回）","0"))
    if not 1<=k<=len(choices):return
    data=json.loads((choices[k-1]/"config/meta.json").read_text())
    free_port(data["port"],exclude=configured_port(p))
    if not confirm("恢复所选备份并替换对应协议的配置及二进制？"):return
    undo=save_snapshot(p);was=is_active(service(p))
    try:restore_snapshot(p,choices[k-1],was)
    except Exception:restore_snapshot(p,undo,was);raise

def menu_protocol(p):
    while True:
        print("\n=== "+PROTO[p]+" ===")
        print("1 安装  2 节点配置  3 修改配置  4 内核更新/切换  5 服务与日志\n6 备份  7 恢复  8 卸载  9 端口跳跃(HY2)  0 返回")
        k=prompt("选项")
        try:
            if k=="1":new_install(p)
            elif k=="2":show(p)
            elif k=="3":
                if p=="snell" and not owned(p) and ext(p):legacy_snell_modify()
                else:modify(p)
            elif k=="4":
                if p=="snell" and not owned(p) and ext(p):legacy_snell_update()
                else:update(p)
            elif k=="5":action(p)
            elif k=="6":print("备份："+str(legacy_snell_backup() if p=="snell" and not owned(p) and ext(p) else save_snapshot(p)))
            elif k=="7":restore_menu(p)
            elif k=="8":uninstall(p)
            elif k=="9" and p=="hy2":set_hopping()
            elif k=="0":return
        except (Failure,OSError,ValueError,KeyError,configparser.Error) as e:print("未完成："+str(e))
def main():
    parser=argparse.ArgumentParser(description="Snell / HY2 / VLESS REALITY 独立三协议管理")
    parser.add_argument("--status",action="store_true");parser.add_argument("--apply-hopping",action="store_true")
    parser.add_argument("--remove-hopping",action="store_true");parser.add_argument("--version",action="version",version=VERSION)
    a=parser.parse_args();os.umask(0o077)
    root_required()
    if a.apply_hopping or a.remove_hopping:apply_hop(a.remove_hopping);return
    if a.status:status();return
    with open("/run/lock/shv-proxy.lock","a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Failure("已有管理脚本正在运行，请勿同时修改。")
        while True:
            print("\n====== SHV Proxy "+VERSION+" ======");status()
            print("1 Snell V4/V5/V6\n2 Hysteria2\n3 VLESS REALITY\n4 安装本地快捷命令 shv-proxy\n0 退出")
            k=prompt("请选择")
            if k=="0":return
            if k in ("1","2","3"):menu_protocol(("snell","hy2","reality")[int(k)-1])
            elif k=="4":
                if confirm("安装管理脚本快捷命令？"):install_shortcut();print("以后输入 shv-proxy 即可。")
if __name__=="__main__":
    try:main()
    except (Failure,ValueError,OSError) as e:print("未完成："+str(e),file=sys.stderr);sys.exit(1)
    except (KeyboardInterrupt,EOFError):print("\n已退出。");sys.exit(130)
