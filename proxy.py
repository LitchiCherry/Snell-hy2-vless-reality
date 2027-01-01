#!/usr/bin/env python3
# SHV-PROXY MANAGER
# 独立实现：三协议均使用 sing-box，每项独立进程、配置、备份。
# 同一校验过的归档供三个服务各自安装，不共享可变的可执行文件。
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
import unicodedata
import uuid
import tarfile
from pathlib import Path

VERSION = "2.2.30"
REPO = "LitchiCherry/Snell-hy2-vless-reality"
MANAGER_HEADER = b"#!/usr/bin/env python3\n# SHV-PROXY MANAGER\n"
LOCK = {'mirror_tag': 'sing-box-1.14.13-rkit.1',
 'core_version': '1.14.13-rkit.1',
 'revision': 'e154af25aba0511eb2d8efd89178c5e2ed619007',
 'assets': [{'protocol': 'sing-box',
             'version': '1.14.13-rkit.1',
             'arch': 'amd64',
             'name': 'sing-box-1.14.13-rkit.1-linux-amd64.tar.gz',
             'sha256': 'ed3d9aa3a64b881a5386a029c59aa244cb7da44fdda22cbf6bce5b1813885dda',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-linux-amd64.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.13-rkit.1',
             'arch': 'arm64',
             'name': 'sing-box-1.14.13-rkit.1-linux-arm64.tar.gz',
             'sha256': '8777c8aabab7630de375c66ccd5455102664cc2f33543a3fd0b92d2598d22acb',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-linux-arm64.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.13-rkit.1',
             'arch': '386',
             'name': 'sing-box-1.14.13-rkit.1-linux-386.tar.gz',
             'sha256': '745c4ee33c9c20201c537bc2e4322755fb79429f45c129d85a5e6921887e96ce',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-linux-386.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.13-rkit.1',
             'arch': 'armv7',
             'name': 'sing-box-1.14.13-rkit.1-linux-armv7.tar.gz',
             'sha256': '8535602e1ff44a55369067bd8170fb4cbaba25a6690e5d29ee59f71a3be2da74',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-linux-armv7.tar.gz',
             'mirror': True}],
 'sources': [{'name': 'sing-box-1.14.13-rkit.1-source.tar.gz',
              'sha256': 'ebd8df6ef34b758df5ae52cf916943ecd73b74d2866f2e24909a1978e4b9ebb0',
              'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-source.tar.gz'},
             {'kind': 'offline-build',
              'name': 'sing-box-1.14.13-rkit.1-offline-source.tar.gz',
              'sha256': '26022dfc7a5e6e5be46b2cd3c70f8cabee640ee11a0f34991c7619fd58b2a712',
              'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.13-rkit.1/sing-box-1.14.13-rkit.1-offline-source.tar.gz'}],
 'modules_sha256': {'amd64': 'ed93d5cec720bdc0dd42eb0de04a5a5b2808655390aa824c3a6565f90016e5c5',
                    'arm64': 'ed93d5cec720bdc0dd42eb0de04a5a5b2808655390aa824c3a6565f90016e5c5',
                    '386': 'ed93d5cec720bdc0dd42eb0de04a5a5b2808655390aa824c3a6565f90016e5c5',
                    'armv7': 'ed93d5cec720bdc0dd42eb0de04a5a5b2808655390aa824c3a6565f90016e5c5'}}
PREVIOUS_CORE = {'mirror_tag': 'sing-box-1.14.12-rkit.1',
 'core_version': '1.14.12-rkit.1',
 'revision': '68c269c0f816ab3740a29f8531ba544e56694506',
 'assets': [{'protocol': 'sing-box',
             'version': '1.14.12-rkit.1',
             'arch': 'amd64',
             'name': 'sing-box-1.14.12-rkit.1-linux-amd64.tar.gz',
             'sha256': 'ba52d0c0e2f4e8743b17bfa189efd4def5dda4948e60e7512a9d1cdc2a0b3ea2',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.12-rkit.1/sing-box-1.14.12-rkit.1-linux-amd64.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.12-rkit.1',
             'arch': 'arm64',
             'name': 'sing-box-1.14.12-rkit.1-linux-arm64.tar.gz',
             'sha256': '36cd2303427fb37a8f8b9dfb0849c1add55d22e00c3ddb6c650d31d4fa5b9f08',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.12-rkit.1/sing-box-1.14.12-rkit.1-linux-arm64.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.12-rkit.1',
             'arch': '386',
             'name': 'sing-box-1.14.12-rkit.1-linux-386.tar.gz',
             'sha256': 'bfb6a7b0eed02b84604f061ee4582ec7a6ecd3714792c391e2bcd50fc7b2182b',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.12-rkit.1/sing-box-1.14.12-rkit.1-linux-386.tar.gz',
             'mirror': True},
            {'protocol': 'sing-box',
             'version': '1.14.12-rkit.1',
             'arch': 'armv7',
             'name': 'sing-box-1.14.12-rkit.1-linux-armv7.tar.gz',
             'sha256': '31380c491acf841a4a4621cfd393d201fb81dd71b8e7786b47307fc5945b08c8',
             'url': 'https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/sing-box-1.14.12-rkit.1/sing-box-1.14.12-rkit.1-linux-armv7.tar.gz',
             'mirror': True}]}
CORE_VERSION = LOCK["core_version"]

ROOT = Path("/etc/shv-proxy")
BIN = Path("/usr/local/lib/shv-proxy")
CACHE = Path("/var/cache/shv-proxy")
BACKUP = Path("/var/backups/shv-proxy")
UNIT = Path("/etc/systemd/system")
SHORTCUT = Path("/usr/local/bin/Rkit")
PROTO = {"snell": "Snell", "hy2": "Hysteria2", "reality": "VLESS REALITY (Vision)"}
BINNAME = {p:"sing-box" for p in PROTO}
OLD_BINNAME = {"snell":"snell-server","hy2":"hysteria","reality":"xray"}
LEGACY = {
    "snell": ("snell.service", Path("/etc/snell/snell-server.conf"), Path("/usr/local/bin/snell-server")),
    "hy2": ("hysteria-server.service", Path("/etc/hysteria/config.yaml"), Path("/usr/local/bin/hysteria")),
    "reality": ("xray.service", Path("/etc/v2ray-agent/xray/conf"), Path("/etc/v2ray-agent/xray/xray"))
}
ARCH = {"x86_64":"amd64","amd64":"amd64","aarch64":"arm64","arm64":"arm64",
        "i386":"386","i686":"386","armv7l":"armv7"}
ASSET_DIR = Path(os.environ["SHV_ASSET_DIR"]) if os.environ.get("SHV_ASSET_DIR") else None

class Failure(Exception): pass


class Cancelled(Failure):
    pass


class PortConflict(Failure):
    pass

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
def conf(p): return cfgdir(p) / "config.json"
def meta(p): return cfgdir(p) / "meta.json"
def binary(p): return bindir(p) / BINNAME[p]
def service(p): return f"shv-{p}.service"
def unitpath(p): return UNIT / service(p)
def read_meta(p): return json.loads(meta(p).read_text())
def owned(p):
    if not (meta(p).is_file() and unitpath(p).is_file() and binary(p).is_file()): return False
    return read_meta(p).get("backend")=="sing-box"
def old_owned(p):
    if not (meta(p).is_file() and unitpath(p).is_file() and (bindir(p)/OLD_BINNAME[p]).is_file()):return False
    return not read_meta(p).get("backend")
def ownership(p): return owned(p) or old_owned(p)

def is_active(unit):
    return run(["systemctl","is-active","--quiet",unit],check=False).returncode==0
def set_boot_start(unit, enabled):
    action = "enable" if enabled else "disable"
    run(["systemctl", action, unit])
    state = run(["systemctl", "show", "-p", "UnitFileState", "--value", unit]).stdout.strip()
    accepted = {"enabled"} if enabled else {"disabled", "masked"}
    if state not in accepted:
        wanted = "启用" if enabled else "取消"
        raise Failure(f"未能确认 {wanted}开机启动（systemd 状态 {state or '未知'}）。")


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

def menu_screen(title):
    if sys.stdout.isatty() and os.environ.get("TERM") not in (None, "", "dumb"):
        print("\033[2J\033[H", end="")
    print(f"=== {title} ===")


def menu_result():
    if sys.stdin.isatty() and sys.stdout.isatty():
        prompt("按回车返回上一级")


def prompt(s, default=None):
    suffix = f" [{default}]" if default is not None else ""
    return input(s+suffix+": ").strip() or (str(default) if default is not None else "")
def confirm(s, *, default=True):
    while True:
        answer = prompt(s + " [y/n]").lower()
        if answer in ("", "y", "n"):
            return answer == "y" or (not answer and default)
        print("请输入 y 或 n。")

def menu_choice(allowed, label="请选择", default=None):
    options = {str(key).lower() for key in allowed}
    while True:
        value = prompt(label, default).lower()
        if value in options:
            return value
        print("请输入菜单中列出的选项。")


def input_value(label, validate, default=None):
    while True:
        value = prompt(label + "（0 取消）", default)
        if value == "0":
            raise Cancelled()
        try:
            return validate(value)
        except (Failure, ValueError) as exc:
            print(f"{exc} 请重新输入。")


def validate_port(s):
    if not re.fullmatch(r"[0-9]{1,5}",str(s)):
        raise Failure("请输入 1–65535 的整数端口。")
    n=int(s)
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
    if not ownership(p): return None
    try: return int(json.loads(meta(p).read_text())["port"])
    except (OSError, ValueError, KeyError): return None

def free_port(n, exclude=None, ignore_hop=False, used_ports=None):
    if n != exclude:
        check_port_range(n, n, ignore_hop=ignore_hop, used_ports=used_ports)


def check_port_range(lo, hi, *, ignore_hop=False, used_ports=None):
    for _, port in sorted(listening() if used_ports is None else used_ports):
        if lo <= port <= hi:
            raise PortConflict(f"端口 {port} 已被 TCP/UDP 服务占用。")
    for protocol in PROTO:
        port = configured_port(protocol)
        if port is not None and lo <= port <= hi:
            raise PortConflict(f"端口 {port} 已分配给 {PROTO[protocol]}（即使已停止）。")
        external = ext(protocol)
        if not external:
            continue
        _, config, _ = external
        try:
            if config.is_file():
                text = config.read_text()
            elif config.is_dir():
                text = "\n".join(f.read_text() for f in config.glob("*.json") if f.stat().st_size < 2_000_000)
            else:
                continue
        except OSError:
            continue
        pattern = r'(?im)(?:^\s*listen\s*[:=]\s*[^\r\n]*:|"port"\s*:\s*|^\s*port\s*[:=]\s*)(\d{1,5})\b'
        for match in re.finditer(pattern, text):
            port = int(match[1])
            if lo <= port <= hi:
                raise PortConflict(f"端口 {port} 出现在已有 {PROTO[protocol]} 配置中。")
    if not ignore_hop and ownership("hy2"):
        hopping = read_meta("hy2").get("hop")
        if hopping and lo <= hopping[1] and hi >= hopping[0]:
            raise PortConflict("端口与本脚本 HY2 跳跃范围重叠。")


def choose_port(default=None, *, label="服务端口", exclude=None):
    if default is None:
        for _ in range(100):
            candidate = secrets.randbelow(50000)+10000
            try:
                free_port(candidate)
                default = candidate
                break
            except PortConflict:
                continue

    while True:
        port = input_value(label, validate_port, default)
        try:
            free_port(port, exclude=exclude)
            return port
        except PortConflict as exc:
            print(f"{exc} 请重新输入。")
            if port == default:
                default = None


def host(s):
    s=s.strip()
    if s.startswith("[") and s.endswith("]"):
        s=s[1:-1]
    try: return str(ipaddress.ip_address(s))
    except ValueError:
        if re.fullmatch(r"[0-9.]+",s) or not re.fullmatch(r"(?=.{1,253}$)(?:[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?\.)+[a-zA-Z0-9](?:[a-zA-Z0-9-]{0,61}[a-zA-Z0-9])?",s):
            raise Failure("请输入有效公网 IP 或域名。")
        return s.lower()

def endpoint(h,p): return f"[{h}]:{p}" if ":" in h else f"{h}:{p}"
def safe_secret(s, minlen=12, maxlen=255):
    if len(s)<minlen or len(s)>maxlen or any(c in s for c in "\r\n\x00"):
        raise Failure(f"密码长度须为 {minlen}–{maxlen} 字符，不允许换行。")
    return s
def snell_psk():
    return "".join(secrets.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789") for _ in range(20))


def secret_input(label, generate=None):
    import getpass
    while True:
        value = getpass.getpass(label+"（回车随机生成，0 取消）: ")
        if value=="0":
            raise Cancelled()
        try:
            value = safe_secret(value or (generate() if generate else secrets.token_urlsafe(24)))
            if generate is snell_psk and not re.fullmatch(r"[A-Za-z0-9_-]{12,255}",value):
                raise Failure("Snell PSK 只可使用字母、数字、下划线或短横线。")
            return value
        except Failure as exc:
            print(f"{exc} 请重新输入。")


def sha(p):
    h=hashlib.sha256()
    with p.open("rb") as f:
        for b in iter(lambda:f.read(1024*1024),b""): h.update(b)
    return h.hexdigest()
def core_lock(version):
    for release in (LOCK, PREVIOUS_CORE):
        if release["core_version"] == version:
            return release
    raise Failure(f"没有固定的 sing-box {version} 资源。")


def asset(p="sing-box",version=CORE_VERSION,arch=None):
    arch=arch or ARCH.get(platform.machine())
    for a in core_lock(version)["assets"]:
        if (a["protocol"],a["version"],a["arch"])==("sing-box",version,arch): return a
    raise Failure(f"没有固定的 sing-box {version} / {arch} 资源。")
def obtain(a):
    release = core_lock(a["version"])
    if a not in release["assets"]:
        raise Failure("资源未列入核心清单。")
    mkdir(CACHE)
    path=CACHE/a["name"]
    for local in ([ASSET_DIR/a["name"]] if ASSET_DIR else []) + [path]:
        if local.is_file():
            if sha(local)!=a["sha256"]:
                raise Failure(f"{local.name} SHA-256 校验失败；请删除损坏文件或更换正确文件。")
            return local
    url=f"https://github.com/{REPO}/releases/download/{release['mirror_tag']}/{a['name']}"
    fd,n=tempfile.mkstemp(prefix=".asset-",dir=CACHE); os.close(fd); tmp=Path(n)
    try:
        print("下载固定资源："+a["name"],flush=True)
        try:
            with urllib.request.urlopen(url,timeout=60) as r, tmp.open("wb") as w:
                shutil.copyfileobj(r,w)
        except Exception as e:
            raise Failure("固定镜像不可用。可将校验一致的文件放在 SHV_ASSET_DIR 目录后重试；不会改动现有节点。") from e
        if sha(tmp)!=a["sha256"]: raise Failure("下载资源 SHA-256 不匹配，已拒绝安装。")
        os.chmod(tmp,0o600); os.replace(tmp,path); return path
    finally:
        tmp.unlink(missing_ok=True)

def stage_binary(p,version,dest):
    a=asset(version=version); src=obtain(a)
    with tarfile.open(src,"r:gz") as t:
        names=[m for m in t.getmembers() if m.isfile() and Path(m.name).name=="sing-box"]
        if len(names)!=1:raise Failure("压缩包缺少唯一的 sing-box 内核。")
        with t.extractfile(names[0]) as f:write(dest,f.read(),0o755)
    out=run([dest,"version"]).stdout
    if f"sing-box version {version}" not in out or core_lock(version)["revision"] not in out:
        raise Failure("核心版本或源码修订不匹配。")
    return a

def version_select(p):
    if p=="snell":
        print("1 Snell V5（兼容 V4 TCP）\n2 Snell V6\n0 返回上一级")
        version = menu_choice("012","选择 Snell 版本",1)
        if version == "0":
            raise Cancelled()
        return {"1":"5","2":"6"}[version]
    return "2" if p=="hy2" else "vision"

def reality_key(b):
    r=run([b,"generate","reality-keypair"]).stdout
    values={}
    for l in r.splitlines():
        if ":" in l:
            k,v=l.split(":",1);values[k.strip().lower().replace(" ","")]=v.strip()
    priv=values.get("privatekey");pub=values.get("publickey")
    if not priv or not pub or not re.fullmatch(r"[A-Za-z0-9_-]{43}",pub) or not re.fullmatch(r"[A-Za-z0-9_-]{43}",priv):
        raise Failure("无法识别 sing-box REALITY 密钥输出。")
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

def reality_target(address="www.debian.org", port=443):
    while True:
        address = input_value("REALITY 目标站点", host, address)
        port = input_value("目标 TLS 端口", validate_port, port)
        try:
            test_target(address, port)
            return address, port
        except Failure as exc:
            print(f"{exc} 请重新填写目标站点或端口。")


def public_ip(value, version):
    if "%" in value:
        return None
    try:
        address = ipaddress.ip_address(value)
    except ValueError:
        return None
    if (address.version != version or not address.is_global or address.is_multicast
            or address.is_reserved or address.is_loopback or address.is_link_local
            or getattr(address, "ipv4_mapped", None)):
        return None
    return str(address)


def route_address(version):
    # UDP connect selects an outbound source locally. No datagram is sent.
    family, destination = ((socket.AF_INET, "1.1.1.1") if version == 4 else
                           (socket.AF_INET6, "2606:4700:4700::1111"))
    try:
        with socket.socket(family, socket.SOCK_DGRAM) as sock:
            sock.connect((destination, 443))
            return sock.getsockname()[0]
    except OSError:
        return None


def nat_address(version):
    url = "https://api.ipify.org" if version == 4 else "https://api6.ipify.org"
    try:
        answer = run(["curl", "-q", "-fsS", f"-{version}", "--noproxy", "*",
                      "--connect-timeout", "2", "--max-time", "4",
                      "--max-filesize", "128", url], timeout=5)
        return public_ip(answer.stdout.strip(), version)
    except (Failure, UnicodeError):
        return None


def detect_server_address(versions):
    # SSH_CONNECTION contains client IP/port followed by server IP/port.
    ssh = os.environ.get("SSH_CONNECTION", "").split()
    local = ssh[2] if len(ssh) == 4 else ""
    for version in versions:
        address = public_ip(local, version)
        if address:
            return address
    private_routes = []
    for version in versions:
        source = route_address(version)
        if not source:
            continue
        address = public_ip(source, version)
        if address:
            return address
        private_routes.append(version)
    if private_routes and shutil.which("curl") and os.environ.get("RKIT_NO_IP_LOOKUP") != "1":
        for version in private_routes:
            address = nat_address(version)
            if address:
                return address
    return None


def server_address(versions=(4, 6)):
    while True:
        detected=detect_server_address(versions)
        if detected and confirm(f"公网 IP {detected}，使用此地址？"):
            return detected
        value=prompt("输入公网 IP 或域名（回车重试，0 取消）")
        if not value:
            continue
        if value=="0":
            raise Cancelled()
        try:
            value=host(value)
            if ":" in value and 6 not in versions:
                raise Failure("此服务仅监听 IPv4。")
            return value
        except Failure as exc:
            print(exc)


def client_networks():
    while True:
        raw=prompt("限制访问来源 IP（IP/CIDR，逗号分隔；回车 = all，0 取消）")
        if raw=="0":
            raise Cancelled()
        if raw.lower() in ("", "all"):
            return []
        try:
            networks=[ipaddress.ip_network(x.strip(),strict=True) for x in raw.split(",")]
        except ValueError:
            print("请输入有效的 IP/CIDR，或直接回车允许任意来源。")
            continue
        if any(n.prefixlen==0 for n in networks):
            print("允许任意来源请直接回车或输入 all。")
            continue
        need("nft")
        return [str(n) for n in networks]


def egress_policy_path():
    return ROOT / "ipv6-egress.json"


def load_egress_policy():
    path = egress_policy_path()
    if path.exists() or path.is_symlink():
        trusted_path(path)
        policy = json.loads(path.read_text())
        if not isinstance(policy, dict) or not isinstance(policy.get("local"), list) or not isinstance(policy.get("sources"), dict):
            raise Failure("IPv6 白名单数据格式无效。")
        return policy
    return {"local": [], "sources": {}}


def parse_egress_rules(text, behavior="classical"):
    fields = {"DOMAIN": "domain", "DOMAIN-SUFFIX": "domain_suffix",
              "DOMAIN-KEYWORD": "domain_keyword", "DOMAIN-REGEX": "domain_regex"}
    rules = []
    for lineno, line in enumerate(text.splitlines(), 1):
        line = re.split(r"\s+(?:#|//)", line, maxsplit=1)[0].strip()
        if not line or line.startswith(("#", "//")) or line in ("payload:", "rules:", "---", "..."):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        if len(line) >= 2 and line[0] == line[-1] and line[0] in ("'", '"'):
            line = line[1:-1]
        try:
            if behavior == "domain" or ("," not in line and behavior == "classical"):
                try:
                    ipaddress.ip_network(line, strict=False)
                except ValueError:
                    kind = "DOMAIN-SUFFIX" if line.startswith(("+.", ".")) else "DOMAIN"
                    line = f"{kind},{line.lstrip('+.')}"
                else:
                    line = f"IP-CIDR,{line}"
            if behavior == "ipcidr":
                line = f"IP-CIDR,{line}"
            parts = [part.strip() for part in line.split(",")]
            kind = parts[0].upper()
            if len(parts) < 2 or not parts[1]:
                raise ValueError("缺少域名、IP 或网段")
            value = parts[1]
            modifiers = [part.lower() for part in parts[2:]]
            if len(modifiers) > 2 or (len(modifiers) == 2 and modifiers[-1] != "no-resolve"):
                raise ValueError("规则参数不受支持")
            if "src" in modifiers or (kind in fields and "no-resolve" in modifiers):
                raise ValueError("只支持目标地址规则")
            if kind in ("IP-CIDR", "IP-CIDR6"):
                network = ipaddress.ip_network(value, strict=False)
                if network.version != 6:
                    raise ValueError("IPv4 地址不能经原生 IPv6 直连，请使用域名或 IPv6 网段")
                if network.prefixlen == 0:
                    raise ValueError("白名单不能使用覆盖所有 IPv6 地址的 ::/0")
                rule = {"ip_cidr": [str(network)]}
            elif kind in fields:
                if kind in ("DOMAIN", "DOMAIN-SUFFIX"):
                    value = value.lower().rstrip(".").encode("idna").decode("ascii")
                    if len(value) > 253 or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                                                for label in value.split(".")):
                        raise ValueError("域名格式不受支持")
                if not value or len(value) > 512 or any(ord(char) < 32 for char in value):
                    raise ValueError("域名规则无效")
                if kind == "DOMAIN-REGEX" and value in (".*", "^.*$", ".+"):
                    raise ValueError("白名单不能使用匹配所有域名的表达式")
                rule = {fields[kind]: [value]}
            else:
                raise ValueError(f"不支持的规则类型 {kind[:40]}")
        except (ValueError, UnicodeError) as error:
            raise Failure(f"第 {lineno} 行：{error}") from error
        if rule not in rules:
            rules.append(rule)
        if len(rules) > 5000:
            raise Failure("每个规则文件最多支持 5000 条不同的白名单规则。")
    return rules


def download_rule_text(url):
    need("curl")
    parsed = urllib.parse.urlsplit(url)
    if (parsed.scheme != "https" or not parsed.hostname or parsed.username is not None
            or parsed.port not in (None, 443) or parsed.fragment):
        raise Failure("请使用不含用户名或密码的 HTTPS 规则文件直链。")
    host = parsed.hostname
    if not re.fullmatch(r"[a-zA-Z0-9.-]+", host):
        raise Failure("规则文件主机名无效。")
    try:
        addresses = socket.getaddrinfo(host, 443, socket.AF_INET, socket.SOCK_STREAM)
    except OSError as error:
        raise Failure("无法解析规则文件的公网 IPv4 地址。") from error
    ips = list(dict.fromkeys(answer[4][0] for answer in addresses))
    if not ips or any(not ipaddress.ip_address(ip).is_global for ip in ips):
        raise Failure("规则文件地址必须解析到公网 IPv4。")
    with tempfile.TemporaryDirectory() as directory:
        dest = Path(directory) / "rules"
        result = run(["curl", "-q", "--noproxy", "*", "--ipv4", "--proto", "=https",
                      "--resolve", f"{host}:443:{','.join(ips)}", "--max-time", "20",
                      "--max-filesize", "1048576", "-fsS", "-w", "%{http_code}", "-o", dest, "--", url],
                     check=False)
        if result.returncode or result.stdout != "200":
            raise Failure("远程规则下载失败，请检查 HTTPS 直链和网络。")
        return dest.read_text(encoding="utf-8-sig")


def download_egress_rules(url, behavior):
    rules = parse_egress_rules(download_rule_text(url), behavior)
    if not rules:
        raise Failure("远程规则文件没有可用条目。")
    return rules


def egress_matches(policy):
    return policy["local"] + [rule for source in policy["sources"].values() for rule in source["rules"]]


def legacy_egress_config(config):
    config["outbounds"] = [{"type": "direct", "tag": "direct"}]
    config["route"]["rules"] = [
        rule for rule in config["route"]["rules"]
        if rule.get("action") != "resolve" and rule.get("ip_cidr") != ["::/0"]
    ]
    index = int("source_ip_cidr" in config["route"]["rules"][0])
    config["route"]["rules"].insert(index, {"action": "resolve"})
    return config


def test_ipv6_egress():
    """Check live routing with a temporary loopback proxy and the pinned core."""
    need("curl")
    check_ipv6_egress()
    apple = "https://gspe1-ssl.ls.apple.com/pep/gcc"
    direct = run(["curl", "-q", "-6", "--proxy", "", "--noproxy", "*", "--http1.1",
                  "-fsS", "--max-time", "15", "-w", "\n%{local_ip}", apple])
    code, address = direct.stdout.strip().rsplit("\n", 1)
    source = ipaddress.IPv6Address(address)
    if source.ipv4_mapped or not source.is_global or not re.fullmatch(r"[A-Z]{2}", code):
        raise Failure("未从本机公网 IPv6 直接取得 Apple GCC。")
    policy = {"local": parse_egress_rules("DOMAIN,gspe1-ssl.ls.apple.com"), "sources": {}}
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        candidate = work / "sing-box"
        stage_binary("hy2", CORE_VERSION, candidate)
        with socket.socket() as listener:
            listener.bind(("127.0.0.1", 0))
            port = listener.getsockname()[1]
        config = sb_config({"type":"socks", "listen":"127.0.0.1", "listen_port":port}, {}, policy)
        config["log"] = {"level": "info", "output": str(work/"routing.log")}
        path = work / "test.json"
        write(path, jd(config))
        verify_config("hy2", candidate, path)
        with subprocess.Popen([candidate, "run", "-c", path], stdout=subprocess.DEVNULL,
                              stderr=subprocess.DEVNULL) as proc:
            try:
                for _ in range(50):
                    if proc.poll() is not None:
                        raise Failure("临时出口测试服务未能启动。")
                    try:
                        with socket.create_connection(("127.0.0.1", port), timeout=0.1):
                            break
                    except OSError:
                        time.sleep(0.1)
                else:
                    raise Failure("临时出口测试服务启动超时。")
                curl = ["curl", "-q", "--noproxy", "", "--socks5-hostname", f"127.0.0.1:{port}",
                        "--http1.1", "-fsS", "--max-time", "15"]
                via = run([*curl, apple]).stdout.strip()
                normal = ipaddress.IPv4Address(run([*curl, "https://api64.ipify.org"]).stdout.strip())
                if via != code:
                    raise Failure(f"Apple GCC 直连 IPv6 为 {code}，通过白名单为 {via}。")
                log = (work/"routing.log").read_text()
                if not any("outbound/direct[ipv6-whitelist]" in line and "gspe1-ssl.ls.apple.com" in line
                           for line in log.splitlines()):
                    raise Failure("未确认 Apple GCC 命中 IPv6 出口。")
                print(f"Apple GCC {via}，命中 IPv6 出口；未列入白名单的探测站返回 IPv4 {normal}。")
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    try:
                        proc.wait(timeout=5)
                    except subprocess.TimeoutExpired:
                        proc.kill()


def check_ipv6_egress():
    need("ip")
    result = run(["ip", "-6", "-j", "route", "get", "2606:4700:4700::1111"], check=False)
    routes = json.loads(result.stdout or "[]")
    if not routes or result.returncode:
        raise Failure("当前没有可用 IPv6 出站路由，白名单未应用。")
    route = routes[0]
    device = route.get("dev", "")
    flag = Path("/proc/sys/net/ipv6/conf") / device / "disable_ipv6"
    address = route.get("prefsrc") or route.get("src")
    if not device or not flag.is_file() or flag.read_text().strip() != "0" or not address:
        raise Failure("实际出站网卡未启用 IPv6，或没有可用的 IPv6 源地址。")
    if not ipaddress.IPv6Address(address).is_global:
        raise Failure("IPv6 出站网卡没有公网源地址。")
    print(f"当前 IPv6 出站网卡 {device}，源地址 {address}。")


def apply_egress_policy(policy):
    if egress_matches(policy):
        check_ipv6_egress()
    apply_node_policy(egress_policy_path(), policy, "IPv6 出口白名单", egress_policy=policy)


def apply_node_policy(path, policy, label, *, automatic=False, before_apply=None, **config_options):
    original = path.read_bytes() if path.exists() else None
    pending = []
    with tempfile.TemporaryDirectory() as directory:
        for protocol in PROTO:
            if not owned(protocol):
                continue
            require_upgrade(protocol)
            for item in (meta(protocol), conf(protocol), unitpath(protocol)):
                trusted_path(item)
            old = conf(protocol).read_bytes()
            state = read_meta(protocol)
            current = json.loads(config_text(protocol, state, cfgdir(protocol)))
            if json.loads(old) != current:
                if egress_policy_path().exists() or json.loads(old) != legacy_egress_config(current):
                    raise Failure(f"{PROTO[protocol]} 存在手动修改的核心配置，请先核对后再应用 {label}。")
            desired = config_text(protocol, state, cfgdir(protocol), **config_options)
            previous_unit = unitpath(protocol).read_text()
            desired_unit = service_text(protocol, recording=ad_recording(json.loads(desired)))
            if json.loads(old) == json.loads(desired) and previous_unit == desired_unit:
                continue
            candidate = Path(directory) / (protocol + ".json")
            write(candidate, desired)
            try:
                verify_config(protocol, binary(protocol), candidate)
            except Failure as error:
                raise Failure(f"{PROTO[protocol]} 配置校验失败，未应用 {label}。") from error
            pending.append((protocol, old, desired, is_active(service(protocol)), previous_unit, desired_unit))
        if not automatic and not confirm(f"保存{label}设置" + ("，并依次重启配置有变化的运行中节点" if any(item[3] for item in pending) else "") + "？"):
            return False
        if before_apply is not None:
            print("正在检查自动更新定时器…", flush=True)
            before_apply()
        changed = []
        try:
            for index, (protocol, old, desired, active, previous_unit, desired_unit) in enumerate(pending, 1):
                name = PROTO[protocol]
                print(f"[{index}/{len(pending)}] 正在应用 {name} 配置…", flush=True)
                changed.append((protocol, old, active, previous_unit, desired_unit))
                write(conf(protocol), desired)
                if previous_unit != desired_unit:
                    print(f"{name}：正在重新加载 systemd 服务定义…", flush=True)
                    write(unitpath(protocol), desired_unit, 0o644)
                    run(["systemctl", "daemon-reload"])
                if active:
                    print(f"{name}：正在重启并检查监听端口…", flush=True)
                    start_check(protocol)
                    print(f"{name}：服务已恢复运行。", flush=True)
                else:
                    print(f"{name}：配置已写入，启动节点后生效。", flush=True)
            write(path, jd(policy))
        except (Exception, KeyboardInterrupt) as error:
            rollback_failed = []
            for protocol, old, active, previous_unit, desired_unit in reversed(changed):
                print(f"{PROTO[protocol]}：操作中断，正在恢复原配置…", flush=True)
                try:
                    write(conf(protocol), old)
                    if previous_unit != desired_unit:
                        write(unitpath(protocol), previous_unit, 0o644)
                        run(["systemctl", "daemon-reload"])
                    if active:
                        start_check(protocol)
                except Exception:
                    rollback_failed.append(PROTO[protocol])
            if path.exists() and original is None:
                path.unlink()
            elif original is not None:
                write(path, original)
            if rollback_failed:
                raise Failure("以下节点恢复失败：" + "、".join(rollback_failed)) from error
            raise
    print(f"{label}设置已保存。")
    return True


ADS_DEFAULT = "https://pgl.yoyo.org/adservers/serverlist.php?hostformat=nohtml&showintro=0&mimetype=plaintext"
ADS_SERVICE = "rkit-ad-rules.service"
ADS_TIMER = "rkit-ad-rules.timer"


def ads_policy_path():
    return ROOT / "ad-blocking.json"


def load_ads_policy():
    path = ads_policy_path()
    if not path.exists() and not path.is_symlink():
        return {"enabled": False, "hours": 24, "updated": 0, "sources": {ADS_DEFAULT: []}}
    trusted_path(path)
    policy = json.loads(path.read_text())
    if (not isinstance(policy, dict) or not isinstance(policy.get("enabled"), bool)
            or type(policy.get("hours")) is not int or not 1 <= policy["hours"] <= 168
            or type(policy.get("updated")) is not int
            or not isinstance(policy.get("sources"), dict)):
        raise Failure("广告订阅配置格式无效。")
    return policy


def parse_ad_subscription(content):
    domains = set()
    for lineno, raw in enumerate(content.splitlines(), 1):
        line = raw.split("#", 1)[0].strip()
        if not line or line.startswith("!") or line in ("payload:", "---", "..."):
            continue
        if line.startswith("- "):
            line = line[2:].strip()
        word = line.strip("'\042")
        parts = word.split()
        if len(parts) == 2 and parts[0] in ("0.0.0.0", "127.0.0.1", "::"):
            word = parts[1]
        suffix = word.startswith("+.")
        word = word[2:] if suffix else word
        try:
            name = word.rstrip(".").lower().encode("idna").decode("ascii")
            if (len(name) > 253 or "." not in name
                    or not any(char.isalpha() for char in name.rsplit(".", 1)[-1])
                    or any(not re.fullmatch(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?", label)
                           for label in name.split("."))):
                raise ValueError
        except (ValueError, UnicodeError) as error:
            raise Failure(f"广告订阅第 {lineno} 行不是受支持的域名规则。") from error
        domains.add("+." + name if suffix else name)
        if len(domains) > 10000:
            raise Failure("单份广告订阅最多支持 10000 条域名规则。")
    if not domains:
        raise Failure("广告订阅未包含有效域名。")
    return sorted(domains)


def apply_ad_rules(config, policy, egress_policy=None):
    if not policy["enabled"]:
        return config
    entries = sorted({domain for rules in policy["sources"].values() for domain in rules})
    block = {}
    for key, values in (("domain", [v for v in entries if not v.startswith("+.")]),
                        ("domain_suffix", [v[2:] for v in entries if v.startswith("+.")])):
        if values:
            block[key] = values
    if not block:
        return config
    rules = config["route"]["rules"]
    insert = int(bool(rules and "source_ip_cidr" in rules[0]))
    egress = load_egress_policy() if egress_policy is None else egress_policy
    allowed_ipv6 = [cidr for item in egress_matches(egress) for cidr in item.get("ip_cidr", [])]
    # Before sniffing or resolving, match only literal destinations. A name
    # found in the payload must not turn an unlisted IPv6 address into an exit exception.
    guard = {"ip_cidr": ["::/0"], "action": "reject"}
    if allowed_ipv6:
        guard = {"type": "logical", "mode": "and", "action": "reject", "rules": [
            {"ip_cidr": ["::/0"]}, {"ip_cidr": allowed_ipv6, "invert": True},
        ]}
    deny = dict(block, action="reject")
    if policy.get("record"):
        config["log"]["level"] = "debug"
        config["route"].setdefault("rule_set", []).append(
            {"type": "inline", "tag": AD_RULE_TAG, "rules": [block]})
        deny = {"rule_set": AD_RULE_TAG, "action": "reject"}
    rules[insert:insert] = [
        guard,
        {"ip_cidr": ["0.0.0.0/0", "::/0"], "action": "sniff",
         "sniffer": ["http", "tls", "quic"], "timeout": "300ms"},
        deny,
    ]
    return config


def ads_units():
    return {
        ADS_SERVICE: "[Unit]\nDescription=Refresh Rkit ad domain subscriptions\n"
                     "After=network-online.target\nWants=network-online.target\n"
                     f"[Service]\nType=oneshot\nExecStart=/usr/bin/python3 -I {SHORTCUT} --refresh-ads\n",
        ADS_TIMER: "[Unit]\nDescription=Check when Rkit ad domain subscriptions need refreshing\n"
                   f"[Timer]\nOnCalendar=hourly\nPersistent=true\nUnit={ADS_SERVICE}\n"
                   "[Install]\nWantedBy=timers.target\n",
    }


def check_ads_units():
    for name, content in ads_units().items():
        path = UNIT / name
        if path.exists() or path.is_symlink():
            trusted_path(path)
            if path.read_text() != content:
                raise Failure(f"{name} 已被其他配置使用。")
        elif unit_exists(name):
            raise Failure(f"检测到外部系统服务 {name}。")


def ensure_ads_timer():
    check_ads_units()
    created = []
    for name, content in ads_units().items():
        path = UNIT / name
        if not path.exists():
            write(path, content, 0o644)
            created.append(path)
    if created:
        run(["systemctl", "daemon-reload"])
    elif is_active(ADS_TIMER):
        enabled = run(["systemctl", "show", "-p", "UnitFileState", "--value", ADS_TIMER]).stdout.strip()
        if enabled == "enabled":
            return
    set_boot_start(ADS_TIMER, True)
    run(["systemctl", "start", ADS_TIMER])
    if not is_active(ADS_TIMER):
        raise Failure("广告订阅更新定时器未启动。")


def remove_ads_timer():
    check_ads_units()
    timer = UNIT / ADS_TIMER
    if timer.is_file():
        run(["systemctl", "disable", "--now", ADS_TIMER])
    for name in ads_units():
        (UNIT / name).unlink(missing_ok=True)
    run(["systemctl", "daemon-reload"])


def refresh_ads_policy(policy):
    sources = {url: parse_ad_subscription(download_rule_text(url)) for url in policy["sources"]}
    return dict(policy, sources=sources, updated=int(time.time()))


def refresh_ads_if_due():
    policy = load_ads_policy()
    if policy["enabled"] and time.time() - policy["updated"] >= policy["hours"] * 3600:
        updated = refresh_ads_policy(policy)
        apply_node_policy(ads_policy_path(), updated, "广告域名拦截", automatic=True, ads_policy=updated)


AD_RECORD_PREFIX = "RkitAdBlock "
AD_RULE_TAG = "rkit-ad-block"


def ad_recording(config):
    return any(item.get("tag") == AD_RULE_TAG for item in config["route"].get("rule_set", []))


def consume_ad_log(line, pending):
    match = re.match(r"^(?:INFO|DEBUG)\[\d+\] \[(\d+) [^\]]+\] (.+)$", line)
    if not match:
        return None
    token, message = match.groups()
    inbound = re.search(r"^inbound/[^:]+: .*?inbound (?:packet )?connection to ([^: ]+):\d+$", message)
    sniffed = re.search(r"^router: sniffed (?:packet )?protocol: [^,]+, domain: ([^, ]+)", message)
    if inbound or sniffed:
        domain = (sniffed or inbound)[1].lower().rstrip(".")
        if not re.fullmatch(r"[a-z0-9.-]{1,253}", domain) or "." not in domain or not any(c.isalpha() for c in domain):
            return None
        if sniffed and token in pending:
            return None  # The supplied domain is preferred.
        pending[token] = (domain, "sniffed" if sniffed else "supplied")
        if len(pending) > 4096:
            pending.pop(next(iter(pending)))
        return None
    if re.fullmatch(rf"router: match\[\d+\] rule_set={AD_RULE_TAG} => reject", message):
        return pending.pop(token, None)
    if message.startswith("outbound/"):
        pending.pop(token, None)
    return None


def serve_with_ad_records(protocol, config_path):
    pending = {}
    command = [binary(protocol), "--disable-color", "run", "-c", config_path]
    with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", bufsize=1) as core:
        for line in core.stdout:
            record = consume_ad_log(line.rstrip(), pending)
            if record:
                domain, source = record
                print(AD_RECORD_PREFIX + json.dumps([domain, source], separators=(",", ":")), flush=True)
            elif re.match(r"^(?:WARN|ERROR|FATAL|PANIC)\[", line):
                print(line.rstrip(), file=sys.stderr, flush=True)
        return core.wait()


def show_ad_records(policy):
    if not policy.get("record"):
        print("广告拦截记录未开启。")
        menu_result()
        return
    if not policy["enabled"]:
        print("广告拦截已关闭。这里只显示过去一小时内的命中。")
    summary = {}
    truncated = False
    for protocol in PROTO:
        result = run(["journalctl", "-u", service(protocol), "--since", "1 hour ago",
                      "--grep", "^" + AD_RECORD_PREFIX, "-n", "10001", "-o", "json",
                      "--no-pager", "-q"], check=False)
        if result.returncode and (result.returncode != 1 or result.stderr.strip()):
            raise Failure(f"无法读取 {PROTO[protocol]} 的拦截记录。")
        lines = result.stdout.splitlines()
        truncated |= len(lines) > 10000
        for line in lines[-10000:]:
            try:
                event = json.loads(line)
                domain, source = json.loads(event["MESSAGE"][len(AD_RECORD_PREFIX):])
                stamp = int(event["__REALTIME_TIMESTAMP"])
                if source not in ("supplied", "sniffed") or not re.fullmatch(r"[a-z0-9.-]{1,253}", domain):
                    continue
            except (ValueError, KeyError, TypeError):
                continue
            key = (domain, protocol)
            count, last, last_source = summary.get(key, (0, 0, ""))
            summary[key] = (count + 1, stamp, source) if stamp >= last else (count + 1, last, last_source)
    if not summary:
        print("过去一小时暂无广告域名命中记录。")
        menu_result()
        return
    ordered = sorted(summary.items(), key=lambda item: item[1][1], reverse=True)
    display_ad_record_pages(ordered, truncated)


def display_ad_record_pages(ordered, truncated):
    size = 50
    pages = (len(ordered) + size - 1) // size
    interactive = sys.stdin.isatty() and sys.stdout.isatty()
    for page, start in enumerate(range(0, len(ordered), size), 1):
        if page > 1:
            menu_screen("广告域名拦截记录")
        print(f"最近 1 小时 · 第 {page}/{pages} 页 · 共 {len(ordered)} 条")
        rows = ordered[start:start+size]
        width = max(4, max(len(domain) for (domain, _), _ in rows))
        print("域名" + " " * (width - 4) + "  协议" + " " * 19 + "  次数  最近命中  最近识别方式")
        for (domain, protocol), (count, stamp, source) in rows:
            time_label = time.strftime("%H:%M:%S", time.localtime(stamp / 1000000))
            method = "客户端提供" if source == "supplied" else "IP 嗅探"
            print(f"{domain:<{width}}  {PROTO[protocol]:<23}  {count:>4}  {time_label}  {method}")
        if truncated:
            print("某协议记录超过读取上限，计数只包含最近 10000 次。")
        if not interactive:
            return
        label = "回车看下一页，0 返回上一级" if page < pages else "已到最后一页，回车或输入 0 返回上一级"
        if menu_choice(("", "0"), label) == "0":
            return


def ads_menu():
    while True:
        menu_screen("广告域名拦截")
        policy = load_ads_policy()
        count = len({domain for rules in policy["sources"].values() for domain in rules})
        state = "已开启" if policy["enabled"] else "已关闭"
        print(f"{state} · {len(policy['sources'])} 个订阅 · {count} 条规则 · 每 {policy['hours']} 小时更新")
        if policy["enabled"] and not is_active(ADS_TIMER):
            print("自动更新定时器未运行。保存设置可重新启用。")
        if policy["updated"]:
            print("最近更新：" + time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(policy["updated"])))
        print("仅针对 Rkit 节点转发的流量。")
        print("拦截记录：" + ("已开启" if policy.get("record") else "已关闭"))
        toggle = "关闭" if policy["enabled"] else "开启"
        print(f"1 {toggle}拦截\n2 添加订阅\n3 查看或删除订阅\n4 设置更新频率\n5 立即更新\n6 查看拦截记录\n7 开启或关闭记录\n0 返回上一级")
        choice = menu_choice("01234567")
        if choice == "0":
            return
        try:
            if choice == "6":
                menu_screen("广告域名拦截记录")
                show_ad_records(policy)
                continue
            if choice == "1":
                policy["enabled"] = not policy["enabled"]
                if policy["enabled"]:
                    if not policy["sources"]:
                        raise Failure("请先添加至少一个订阅。")
                    if not all(policy["sources"].values()):
                        policy = refresh_ads_policy(policy)
            elif choice == "2":
                url = prompt("HTTPS 域名规则文件地址（0 取消）")
                if url == "0":
                    continue
                if not url or (url not in policy["sources"] and len(policy["sources"]) >= 5):
                    raise Failure("请输入有效地址，最多可添加五个订阅。")
                policy["sources"][url] = parse_ad_subscription(download_rule_text(url))
            elif choice == "3":
                sources = list(policy["sources"])
                for index, url in enumerate(sources, 1):
                    print(f"{index} {urllib.parse.urlsplit(url).hostname} · {len(policy['sources'][url])} 条")
                print("0 返回上一级")
                index = int(menu_choice(range(len(sources)+1), "选择要删除的订阅", 0))
                if index == 0:
                    continue
                if policy["enabled"] and len(sources) == 1:
                    raise Failure("请先关闭广告拦截，再删除最后一个订阅。")
                del policy["sources"][sources[index-1]]
            elif choice == "4":
                def valid_hours(text):
                    hours = int(text)
                    if not 1 <= hours <= 168:
                        raise ValueError("请输入 1–168 小时。")
                    return hours
                policy["hours"] = input_value("更新间隔（小时）", valid_hours, policy["hours"])
            elif choice == "7":
                if not policy["enabled"] and not policy.get("record"):
                    raise Failure("请先开启广告域名拦截。")
                policy["record"] = not policy.get("record", False)
            else:
                if not policy["sources"]:
                    raise Failure("请先添加订阅。")
                policy = refresh_ads_policy(policy)
            check_ads_units()
            prepare = ensure_ads_timer if policy["enabled"] else None
            saved = apply_node_policy(ads_policy_path(), policy, "广告域名拦截",
                                      before_apply=prepare, ads_policy=policy)
            if saved and not policy["enabled"] and any((UNIT / name).exists() for name in ads_units()):
                remove_ads_timer()
        except Cancelled:
            continue
        except (Failure, OSError, ValueError) as error:
            print(f"未完成：{error}")
        menu_result()


def show_egress_rules(policy):
    groups = [("本地规则", policy["local"])]
    for index, (url, source) in enumerate(policy["sources"].items(), 1):
        host = urllib.parse.urlsplit(url).hostname
        groups.append((f"远程规则 {index}（{host}）", source["rules"]))
    if not policy["sources"]:
        groups.append(("远程规则", []))
    for index, (title, rules) in enumerate(groups):
        if index:
            print()
        print(title)
        if not rules:
            print("  暂无规则")
        for rule in rules:
            for field, values in rule.items():
                kind = "IP-CIDR6" if field == "ip_cidr" else field.upper().replace("_", "-")
                for value in values:
                    print(f"  {kind}  {value}")


def ipv6_egress_menu():
    while True:
        menu_screen("IPv6 出口白名单")
        print("仅对 Rkit 节点转发的流量生效。默认走 IPv4，白名单内的目标走 IPv6。")
        try:
            policy = load_egress_policy()
        except (Failure, OSError, ValueError) as error:
            print(f"无法读取白名单：{error}")
            menu_result()
            return
        print(f"默认出口 IPv4 · 本地规则 {len(policy['local'])} 条 · 远程文件 {len(policy['sources'])} 个")
        print("1 查看白名单\n2 添加本地规则\n3 添加远程 Clash 规则文件\n4 刷新远程规则\n5 删除白名单条目\n0 返回上一级")
        choice = menu_choice("012345")
        if choice == "0":
            return
        try:
            if choice == "1":
                menu_screen("查看 IPv6 出口白名单")
                show_egress_rules(policy)
            elif choice == "2":
                rule = prompt("输入域名、IPv6 或一条 Clash 规则（0 取消）")
                if rule == "0":
                    continue
                entries = parse_egress_rules(rule)
                if not entries:
                    raise Failure("未输入有效规则。")
                for item in entries:
                    if item not in policy["local"]:
                        policy["local"].append(item)
                apply_egress_policy(policy)
            elif choice == "3":
                url = prompt("HTTPS 规则文件直链（0 取消）")
                if url == "0":
                    continue
                print("1 classical\n2 domain\n3 ipcidr\n0 返回")
                kind = menu_choice("0123")
                if kind == "0":
                    continue
                behavior = {"1": "classical", "2": "domain", "3": "ipcidr"}[kind]
                policy["sources"][url] = {"behavior": behavior, "rules": download_egress_rules(url, behavior)}
                apply_egress_policy(policy)
            elif choice == "4":
                for url, source in policy["sources"].items():
                    source["rules"] = download_egress_rules(url, source["behavior"])
                apply_egress_policy(policy)
            else:
                local = policy["local"]
                sources = list(policy["sources"])
                for index, rule in enumerate(local, 1):
                    print(f"{index} {rule}")
                for index, url in enumerate(sources, len(local) + 1):
                    print(f"{index} 远程规则文件 {urllib.parse.urlsplit(url).hostname}")
                print("0 返回")
                index = int(menu_choice(range(len(local) + len(sources) + 1)))
                if index == 0:
                    continue
                if index <= len(local):
                    local.pop(index - 1)
                else:
                    del policy["sources"][sources[index - len(local) - 1]]
                apply_egress_policy(policy)
        except (Failure, OSError, ValueError) as error:
            print(f"未完成：{error}")
        menu_result()


def sb_config(inbound, m, egress_policy=None):
    rules = []
    if m.get("clients"):
        sources = [str(ipaddress.ip_network(v)) for v in m["clients"]]
        rules.append({"source_ip_cidr": sources, "invert": True, "action": "reject"})
    policy = load_egress_policy() if egress_policy is None else egress_policy
    allowed = egress_matches(policy)
    domains = [rule for rule in allowed if "ip_cidr" not in rule]
    if domains:
        rules.append({"type": "logical", "mode": "or", "rules": domains,
                      "action": "resolve", "strategy": "ipv6_only"})
        rules.append({"type": "logical", "mode": "or", "rules": domains, "invert": True,
                      "action": "resolve", "strategy": "ipv4_only"})
    else:
        rules.append({"action": "resolve", "strategy": "ipv4_only"})
    # Check the resolved destination before allowing either managed exit.
    rules.extend([{"ip_is_private": True, "action": "reject"},
                  {"ip_cidr": ["0.0.0.0/8", "100.64.0.0/10", "127.0.0.0/8",
                               "169.254.0.0/16", "168.63.129.16/32", "224.0.0.0/3",
                               "::/128", "::1/128", "fc00::/7", "fe80::/10", "ff00::/8"],
                   "action": "reject"}])
    if allowed:
        rules.append({"type": "logical", "mode": "or", "rules": allowed,
                      "action": "route", "outbound": "ipv6-whitelist"})
    rules.append({"ip_cidr": ["::/0"], "action": "reject"})
    return {"log":{"level":"warn"}, "inbounds":[inbound],
            "dns":{"servers":[{"type":"local","tag":"system"}]},
            "outbounds":[{"type":"direct","tag":"direct",
                          "domain_resolver":{"server":"system","strategy":"ipv4_only"}},
                         {"type":"direct","tag":"ipv6-whitelist",
                          "domain_resolver":{"server":"system","strategy":"ipv6_only"}}],
            "route":{"rules":rules,"final":"direct"}}


def snell_config(m, egress_policy=None):
    v=int(str(m["version"]).split(".")[0]);v=5 if v==4 else v
    if v not in (5,6):raise Failure("Snell 不支持此版本。")
    c={"type":"snell","tag":"snell-in","listen":m.get("listen","0.0.0.0"),"listen_port":m["port"],"version":v,"psk":m["password"]}
    if v==6:c["mode"]=m.get("mode","default")
    else:c["obfs_mode"]=m.get("obfs_mode","none")
    if m.get("tfo"):c["tcp_fast_open"]=True
    return sb_config(c,m,egress_policy)
def hy2_config(m,d, egress_policy=None):
    c={"type":"hysteria2","tag":"hy2-in","listen":m.get("listen","::"),"listen_port":m["port"],
       "users":[{"password":m["password"]}],"tls":{"enabled":True,"certificate_path":str(d/"cert.pem"),"key_path":str(d/"key.pem")}}
    if m.get("obfs"):c["obfs"]={"type":"salamander","password":m["obfs"]}
    return sb_config(c,m,egress_policy)
def reality_config(m, egress_policy=None):
    return sb_config({"type":"vless","tag":"reality-in","listen":m.get("listen","0.0.0.0"),"listen_port":m["port"],
                      "users":[{"uuid":m["uuid"],"flow":"xtls-rprx-vision"}],
                      "tls":{"enabled":True,"server_name":m["sni"],"reality":{"enabled":True,
                           "handshake":{"server":m["target"],"server_port":m["target_port"]},
                           "private_key":m["private"],"short_id":[m["shortid"]]}}},m,egress_policy)
def config_text(p,m,d, *, egress_policy=None, ads_policy=None):
    if p == "snell":
        config = snell_config(m, egress_policy)
    elif p == "hy2":
        config = hy2_config(m, d, egress_policy)
        tls = config["inbounds"][0]["tls"]
        for key in ("certificate", "key"):
            tls[key] = Path(tls.pop(key + "_path")).read_text().splitlines()
    else:
        config = reality_config(m, egress_policy)
    return jd(apply_ad_rules(config, load_ads_policy() if ads_policy is None else ads_policy, egress_policy))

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

def service_text(p, *, recording=False):
    helper = f"/usr/bin/python3 -I {cfgdir(p)}/service-helper.py"
    runner = f"{binary(p)} run -c %d/config.json"
    credential = ""
    if recording:
        credential = f"LoadCredential=runner.py:{cfgdir(p)}/service-helper.py\n"
        runner = f"/usr/bin/python3 -I %d/runner.py --serve-ad-records {p} %d/config.json"
    return f"""[Unit]
Description=Rkit {PROTO[p]}
After=network-online.target nftables.service ufw.service firewalld.service
Wants=network-online.target
[Service]
Type=simple
DynamicUser=yes
User=rkit-{p}
LoadCredential=config.json:{conf(p)}
{credential}UMask=0077
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
PrivateTmp=yes
PrivateDevices=yes
ProtectKernelTunables=yes
ProtectKernelModules=yes
ProtectControlGroups=yes
RestrictAddressFamilies=AF_UNIX AF_INET AF_INET6 AF_NETLINK
CapabilityBoundingSet=CAP_NET_BIND_SERVICE
AmbientCapabilities=CAP_NET_BIND_SERVICE
LimitCORE=0
LimitNOFILE=65536
Restart=on-failure
RestartSec=5
ExecStartPre=+{helper} --network-up {p}
ExecStart={runner}
ExecStopPost=+{helper} --network-down {p}
[Install]
WantedBy=multi-user.target
"""


def install_unit(p):
    # Only the executable path needs traversal. Secrets stay in root-only directories.
    for directory in (BIN, bindir(p)):
        directory.chmod(0o711)
    copy(Path(__file__).resolve(), cfgdir(p)/"service-helper.py")
    recording = ad_recording(json.loads(conf(p).read_text()))
    write(unitpath(p), service_text(p, recording=recording), 0o644)
    run(["systemctl", "daemon-reload"])


def managed_unit_matches(p):
    return unitpath(p).read_text() in (service_text(p), service_text(p, recording=True))


def refresh_service_helpers():
    """Update compatible installed hooks without restarting active services."""
    source = Path(__file__).resolve()
    data = source.read_bytes()
    for protocol in PROTO:
        if not owned(protocol) or not managed_unit_matches(protocol):
            continue
        helper = cfgdir(protocol)/"service-helper.py"
        trusted_path(helper)
        if helper.read_bytes() != data:
            write(helper, data)


def verify_config(p,b,c):
    # Never run an existing executable as root without verifying its contents.
    if b==binary(p):
        trusted_path(b)
        with tempfile.TemporaryDirectory() as t:
            staged=Path(t)/"verified"
            stage_binary(p,read_meta(p)["core_version"],staged)
            if sha(staged)!=sha(b):raise Failure("已安装核心与已验证核心不符。")
            run([staged,"check","-c",c])
        return
    run([b,"check","-c",c])

def start_check(p,u=None):
    u=u or service(p)
    run(["systemctl","restart",u]);time.sleep(2)
    if not is_active(u): raise Failure(f"{u} 未正常启动；查看 journalctl -u {u}。")
    if owned(p):
        m=json.loads(meta(p).read_text())
        wanted="udp" if p=="hy2" else "tcp"
        if (wanted,m["port"]) not in listening():
            raise Failure(f"服务运行但未发现 {wanted.upper()} 监听端口 {m['port']}。")
def trusted_path(path):
    for item in (path, *path.parents):
        st = item.lstat()
        if item.is_symlink() or st.st_uid != os.geteuid() or st.st_mode & 0o022:
            raise Failure(f"路径所有者、权限或链接不安全：{item}")
    if not path.is_file():
        raise Failure("需要普通文件。")


def snapshot_files(p):
    return ("meta.json", "cert.pem", "key.pem") if p=="hy2" else ("meta.json",)


def snapshot_index(p,d):
    return ROOT/".snapshots"/p/(d.name+".json")


def save_snapshot(p,clients=None):
    if not owned(p): raise Failure("该服务未由本脚本管理。")
    d=BACKUP/p/(time.strftime("%Y%m%d-%H%M%S")+"-"+secrets.token_hex(3))
    hashes={}
    for name in snapshot_files(p):
        src=cfgdir(p)/name
        if src.is_symlink():raise Failure("不备份符号链接。")
        if name=="meta.json" and clients is not None:
            previous=read_meta(p)
            previous["clients"]=clients
            write(d/"config"/name,jd(previous))
        else:
            copy(src,d/"config"/name)
        hashes[name]=sha(d/"config"/name)
    write(snapshot_index(p,d),jd(hashes))
    return d


def snapshot_meta(p,d):
    if d.parent != BACKUP/p or d.is_symlink():
        raise Failure("备份目录不可信。")
    index=snapshot_index(p,d)
    if not index.is_file():
        raise Failure("旧备份缺少独立校验记录，拒绝自动恢复。")
    trusted_path(index)
    hashes=json.loads(index.read_text())
    for name in snapshot_files(p):
        f=d/"config"/name
        trusted_path(f)
        if sha(f)!=hashes[name]:
            raise Failure("备份摘要不符，未更改服务。")
    m=json.loads((d/"config/meta.json").read_text())
    if m.get("backend")!="sing-box":raise Failure("备份类型不匹配。")
    return m


def restore_snapshot(p,d,was_active=True,*,core_version=CORE_VERSION):
    m=snapshot_meta(p,d)
    m.setdefault("clients",[])
    m["core_version"]=core_version
    with tempfile.TemporaryDirectory() as t:
        staged=Path(t)/"sing-box"
        stage_binary(p,core_version,staged)
        data=config_text(p,m,d/"config")
        check=Path(t)/"check.json"
        write(check,data)
        verify_config(p,staged,check)
        if unitpath(p).is_file():run(["systemctl","stop",service(p)])
        for name in snapshot_files(p):
            if name!="meta.json":copy(d/"config"/name,cfgdir(p)/name)
        write(meta(p),jd(m))
        write(conf(p),data)
        copy(staged,binary(p),0o755)
        install_unit(p)
    if was_active:start_check(p)
    else:network_hook(p,False)


def collect(p,version):
    m={"backend":"sing-box","core_version":CORE_VERSION,"version":version,"port":choose_port(),"server":server_address()}
    if ":" in m["server"]:
        m["listen"]="::"
    elif p=="hy2" and re.fullmatch(r"[0-9.]+",m["server"]):
        m["listen"]="0.0.0.0"
    m["clients"] = client_networks()
    if p=="snell": m["password"]=secret_input("认证密码",snell_psk)
    elif p=="hy2": m["password"]=secret_input("认证密码")
    if p=="snell":
        m["mode"]="default"
        m["tfo"]=True
        if version=="6":
            print("1 默认加密\n2 unshaped 加密\n0 取消")
            choice=menu_choice("012","选择加密模式",1)
            if choice=="0":
                raise Cancelled()
            m["mode"]="unshaped" if choice=="2" else "default"
        else:m["obfs_mode"]="none"
    elif p=="hy2":
        m["sni"]="www.bing.com"
        m["obfs"]=secret_input("可选 Salamander 密码") if confirm("是否单独开启 Salamander") else None
        m["hop"] = read_hopping_range(m, installing=True)
        if m["hop"]:
            m["hop_owned"] = True
    else:
        m["target"],m["target_port"]=reality_target()
        m["sni"]=m["target"]
    return m
def lowercase_shortcut_owned(alias):
    return alias.is_symlink() and os.readlink(alias) == SHORTCUT.name


def manager_version(data):
    match = re.search(rb'^VERSION = "(\d+)\.(\d+)\.(\d+)"$', data, re.MULTILINE)
    if not data.startswith(MANAGER_HEADER) or not match:
        raise Failure("无法识别 Rkit 管理脚本版本。")
    return tuple(map(int, match.groups()))


def install_shortcut():
    source = Path(__file__).resolve()
    installed = SHORTCUT.exists()
    if SHORTCUT.is_symlink() or (installed and not SHORTCUT.is_file()):
        raise Failure(f"{SHORTCUT} 被其他程序占用，未覆盖。")
    existing = SHORTCUT.read_bytes() if installed else None
    if installed and not existing.startswith(MANAGER_HEADER):
        raise Failure(f"{SHORTCUT} 被其他程序占用，未覆盖。")
    updated = False
    if source != SHORTCUT:
        source_data = source.read_bytes()
        source_version = manager_version(source_data)
        if existing is not None and manager_version(existing) > source_version:
            return True
        if existing is None or existing != source_data or SHORTCUT.stat().st_mode & 0o777 != 0o755:
            copy(source,SHORTCUT,0o755)
            updated = True
    alias = SHORTCUT.with_name("rkit")
    if not lowercase_shortcut_owned(alias):
        if alias.exists() or alias.is_symlink():
            # Case-insensitive filesystems already resolve both spellings.
            if alias.is_symlink() or not alias.samefile(SHORTCUT):
                print(f"{alias} 被其他程序占用，仍可输入 Rkit。")
                return
        else:
            alias.symlink_to(SHORTCUT.name)
            updated = True
    if updated:
        print("输入 rkit 或 Rkit 打开管理菜单。")


def update_manager():
    need("curl")
    if not check_rkit_shortcut():
        raise Failure("没有找到已安装的 Rkit 快捷命令。")
    installed = manager_version(SHORTCUT.read_bytes())
    running = tuple(int(part) for part in VERSION.split("."))
    curl = ["curl", "-q", "-fsSL", "--proto", "=https", "--proto-redir", "=https",
            "--connect-timeout", "8", "--max-time", "30", "--max-redirs", "5"]
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        release = work / "release.json"
        run([*curl, "--max-filesize", "262144", "-o", release,
             f"https://api.github.com/repos/{REPO}/releases/latest"])
        info = json.loads(release.read_text())
        tag = info.get("tag_name", "") if isinstance(info, dict) else ""
        if not isinstance(tag, str) or not re.fullmatch(r"v[0-9]+\.[0-9]+\.[0-9]+", tag):
            raise Failure("无法识别 GitHub 上的最新 Rkit 版本。")
        latest = tuple(int(part) for part in tag[1:].split("."))
        if latest <= installed:
            if running < installed:
                print("已安装更新版本，正在重新打开菜单。", flush=True)
                return True
            print(f"当前已安装 v{'.'.join(map(str, installed))}，无需更新。")
            return False
        base = f"https://github.com/{REPO}/releases/download/{tag}"
        checksum = work / "SHA256SUMS"
        candidate = work / "proxy.py"
        run([*curl, "--max-filesize", "16384", "-o", checksum, f"{base}/SHA256SUMS"])
        digests = re.findall(r"^([0-9a-f]{64})  proxy\.py$", checksum.read_text(), re.MULTILINE)
        if len(digests) != 1:
            raise Failure("发布校验文件未包含唯一的 proxy.py SHA-256。")
        run([*curl, "--max-filesize", "2097152", "-o", candidate, f"{base}/proxy.py"])
        data = candidate.read_bytes()
        if sha(candidate) != digests[0]:
            raise Failure("新版脚本 SHA-256 校验失败，原版本仍可使用。")
        if manager_version(data) != latest:
            raise Failure("脚本版本与 GitHub 发布标签不一致。")
        try:
            compile(data, str(candidate), "exec")
        except (SyntaxError, ValueError) as error:
            raise Failure("新版脚本语法检查失败，原版本仍可使用。") from error
        copy(candidate, SHORTCUT, 0o755)
    print(f"已更新至 Rkit {tag}，正在重新打开菜单。", flush=True)
    return True


def show_hy2_redirects(rules, port=None):
    table = re.search(r"(?m)^table inet shv_hy2 \{\n(.*?)^\}", rules, re.DOTALL)
    redirects = re.findall(r"\budp dport (\d+)(?:-(\d+))? redirect to :(\d+)", table[1]) if table else []
    for first, last, dest in redirects:
        last = last or first
        match = "" if port is None else f"（UDP {port} {'在范围内' if int(first) <= port <= int(last) else '不在范围内'}）"
        print(f"HY2 实际跳跃规则  UDP {first}-{last} → UDP {dest}{match}")
    if not redirects:
        print("未发现 Rkit 的 HY2 跳跃转发规则。")


def port_query():
    """Show live listeners and firewall configuration without modifying either."""
    queries = [
        ("本机监听端口", ["ss", "-lntu"]),
        ("firewalld 活动区域", ["firewall-cmd", "--get-active-zones"]),
        ("firewalld 运行时规则", ["firewall-cmd", "--list-all-zones"]),
        ("nftables", ["nft", "-nn", "list", "ruleset"]),
        ("iptables IPv4", ["iptables", "-w", "5", "-S"]),
        ("iptables IPv6", ["ip6tables", "-w", "5", "-S"]),
    ]
    print("这里只查询 VPS 本机。AWS Lightsail 防火墙、EC2 安全组与公网连通性需另外核对。")
    has_firewall_tool = False
    outputs = []
    for label, command in queries:
        if not shutil.which(command[0]):
            continue
        if command[0] != "ss":
            has_firewall_tool = True
        try:
            result = run(command, check=False, timeout=10)
            if result.returncode:
                output = f"查询失败（退出码 {result.returncode}）。"
            else:
                output = result.stdout.rstrip() or "无输出。"
        except Failure as exc:
            output = str(exc)
        outputs.append((label, output))
    for label, output in outputs:
        print(f"\n=== {label} ===")
        print(output)
    if not has_firewall_tool:
        print("未找到受支持的防火墙查询命令。")
    print("\n请结合规则顺序、来源限制和默认策略判断。多个工具可能显示同一套规则。")


def add_manual_port(port, protocol):
    port = validate_port(port)
    if protocol not in ("tcp", "udp"):
        raise Failure("请选择 TCP 或 UDP。")
    targets = firewall_targets()
    if not targets:
        raise Failure("未识别到可管理的本机防火墙，无需由 Rkit 添加放行规则。")
    if not confirm(f"允许所有来源访问 {protocol.upper()}/{port}？"):
        return
    path = ROOT/".firewall-manual.json"
    records = json.loads(path.read_text()) if path.exists() else []
    for target in targets:
        existing = next((record for record in records
                         if (record["port"],record["proto"],record["target"]) == (port,protocol,target)), None)
        if existing is not None:
            if firewall_rule(existing):
                print(f"{' '.join(target)} 已有 Rkit 的 {protocol.upper()}/{port} 放行规则。")
            continue
        record = dict(target=target,port=port,proto=protocol,tag="Rkit-manual-"+secrets.token_hex(8),
                      priority=1+secrets.randbelow(32767))
        if firewall_rule(record):
            record["owned"] = True
            records.append(record)
            try:
                write(path,jd(records))
            except OSError:
                firewall_rule(record,remove=True)
                raise
            print(f"{' '.join(target)} 已放行 {protocol.upper()}/{port}。")
        else:
            print(f"{' '.join(target)} 保留已有规则。")
    if any(t[0] in ("nft","iptables","ip6tables") for t in targets):
        print("原生规则只写入当前运行配置，系统重启后请核对。")
    print("AWS 等云端入站规则请通过服务商控制台管理。")


def ufw_command(*args):
    need("ufw")
    result = run(["env", "LC_ALL=C", "ufw", *args], check=False, timeout=15)
    if result.returncode:
        raise Failure(result.stderr.strip() or f"UFW 操作失败（退出码 {result.returncode}）。")
    return result.stdout.rstrip()


def add_ufw_port(port, protocol):
    port = validate_port(port)
    if protocol not in ("tcp", "udp"):
        raise Failure("请选择 TCP 或 UDP。")
    if not confirm(f"在 UFW 中向所有来源放行 {port}/{protocol}？"):
        return
    print(ufw_command("allow", f"{port}/{protocol}"))
    print(ufw_command("status", "numbered"))


def delete_ufw_port():
    listing = ufw_command("status", "numbered")
    print(listing)
    if listing.startswith("Status: inactive"):
        print("UFW 当前未启用，无法按运行规则编号删除。")
        return
    rules = {}
    for line in listing.splitlines():
        entry = re.fullmatch(r"\[\s*(\d+)\]\s+(.+)", line.strip())
        if entry:
            rules[entry[1]] = entry[2]
    if not rules:
        print("没有可编号的 UFW 规则。")
        return
    while True:
        choice = menu_choice([*rules, "0"],"输入要删除的规则编号（0 返回上一级）","0")
        if choice == "0":
            return
        rule = rules[choice]
        if re.match(r"\d[\d,:]*(?:/(?:tcp|udp))?(?: on \S+)?(?: \(v6\))?\s+ALLOW IN\s", rule):
            break
        print("请选择一条按端口设置的入站放行规则。")
    if not confirm(f"删除 UFW 规则 [{choice}] {rule}？"):
        return
    if ufw_command("status", "numbered") != listing:
        raise Failure("UFW 规则列表已变化，请重新选择编号。")
    print(ufw_command("--force", "delete", choice))
    print(ufw_command("status", "numbered"))


def firewall_menu():
    while True:
        menu_screen("防火墙管理")
        print("1 查看 UFW 规则\n2 添加 UFW 放行端口\n3 删除 UFW 放行端口\n4 查看端口现状\n0 返回上一级")
        choice = menu_choice("01234")
        if choice == "0":
            return
        try:
            if choice == "1":
                menu_screen("UFW 规则")
                print(ufw_command("status", "numbered"))
            elif choice == "2":
                menu_screen("添加 UFW 放行端口")
                port = input_value("端口",validate_port)
                print("1 TCP\n2 UDP\n0 返回上一级")
                protocol = menu_choice("012","选择协议","1")
                if protocol == "0":
                    continue
                add_ufw_port(port, {"1":"tcp", "2":"udp"}[protocol])
            elif choice == "3":
                menu_screen("删除 UFW 放行端口")
                delete_ufw_port()
            elif choice == "4":
                menu_screen("查看端口现状")
                port_query()
            else:
                continue
        except Cancelled:
            continue
        except (Failure, OSError, ValueError) as exc:
            print("防火墙操作未完成："+str(exc))
        menu_result()


def firewall_targets():
    """Select one manager. Never enable a firewall or reload its ruleset."""
    if shutil.which("ufw"):
        status=run(["env","LC_ALL=C","ufw","status"]).stdout
        if status.startswith("Status: active"):
            if shutil.which("firewall-cmd") and is_active("firewalld"):
                raise Failure("UFW 和 firewalld 同时运行，请手动核对。")
            return [["ufw"]]
        if not status.startswith("Status: inactive"):
            raise Failure("无法识别 UFW 状态。")
    if shutil.which("firewall-cmd") and is_active("firewalld"):
        zones=[line for line in run(["firewall-cmd","--get-active-zones"]).stdout.splitlines()
               if line and not line[0].isspace()]
        if len(zones)>1:
            raise Failure("firewalld 有多个活动区域，请手动选择入口区域。")
        zone=zones[0] if zones else run(["firewall-cmd","--get-default-zone"]).stdout.strip()
        if not re.fullmatch(r"[\w.-]+",zone):
            raise Failure("无法确定 firewalld 区域。")
        return [["firewalld",zone,scope] for scope in ("runtime","permanent")]
    if shutil.which("nft"):
        entries=json.loads(run(["nft","-j","list","ruleset"]).stdout)["nftables"]
        chains=[x["chain"] for x in entries if x.get("chain",{}).get("hook")=="input"
                and x["chain"]["table"] not in {"rkit_src_"+p for p in PROTO}]
        if chains and not all(c["family"] in ("ip","ip6") and c["table"]=="filter"
                              and c["name"]=="INPUT" for c in chains):
            if len(chains)!=1 or chains[0]["family"]!="inet" or chains[0]["type"]!="filter":
                raise Failure("nftables 入口链复杂，请手动核对。")
            c=chains[0]
            if not all(re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*",c[k]) for k in ("table","name")):
                raise Failure("不支持此 nftables 链名。")
            return [["nft",c["table"],c["name"]]]
    result=[]
    for cmd in ("iptables","ip6tables"):
        if shutil.which(cmd):
            rules=run([cmd,"-w","5","-S","INPUT"]).stdout
            if "-P INPUT DROP" in rules or "-A INPUT " in rules:
                result.append([cmd])
    return result

def firewall_rule(record,remove=False):
    """Return True only for a rule we own. Never delete by port alone."""
    target=record["target"]
    kind=target[0]
    proto,port,tag=record["proto"],str(validate_port(record["port"])),record["tag"]
    spec=port+"/"+proto
    if kind=="ufw":
        rules=run(["ufw","show","added"]).stdout.splitlines()
        owned=any(line.replace("'","").replace('"',"").strip()==f"ufw allow {spec} comment {tag}" for line in rules)
        if owned and remove:
            run(["ufw","--force","delete","allow",spec,"comment",tag])
        elif not owned and not remove:
            # UFW may replace the comment of a duplicate rule.
            other="udp" if proto=="tcp" else "tcp"
            if any(re.search(r"(?<!\d)"+port+r"(?!\d)",line) and
                   not re.search(r"/"+other+r"\b",line.split(" comment ",1)[0]) for line in rules):
                print(f"UFW 已有涉及 {spec} 的规则，保留原规则，请核对放行状态。")
                return False
            run(["ufw","allow",spec,"comment",tag])
        return True
    if kind=="firewalld":
        _,zone,scope=target
        base=["firewall-cmd","--zone="+zone]+(["--permanent"] if scope=="permanent" else [])
        # Distinct rich rule, separate from the administrator's --add-port entries.
        rule=f'rule priority="{record["priority"]}" port port="{port}" protocol="{proto}" accept'
        def query(option):
            rc=run(base+[option],check=False).returncode
            if rc not in (0,1):raise Failure("firewalld 查询失败。")
            return rc==0
        exists=query("--query-rich-rule="+rule)
        if remove:
            if exists:run(base+["--remove-rich-rule="+rule])
        elif not exists:
            if query("--query-port="+spec):return False
            run(base+["--add-rich-rule="+rule])
        elif not record.get("owned"):
            raise Failure("firewalld 已有相同规则，未接管。")
        return True
    if kind=="nft":
        chain=["inet",*target[1:]]
        entries=json.loads(run(["nft","-j","-a","list","chain",*chain]).stdout)["nftables"]
        matches=[x["rule"] for x in entries if x.get("rule",{}).get("comment")==tag]
        if matches:
            for rule in matches:
                expected=[{"match":{"op":"==","left":{"payload":{"protocol":proto,"field":"dport"}},"right":int(port)}},{"accept":None}]
                if rule["expr"]!=expected:raise Failure("nft 规则已被外部修改，未覆盖。")
                if remove:run(["nft","delete","rule",*chain,"handle",str(rule["handle"])])
        elif not remove:
            terminal=next((x["rule"]["handle"] for x in entries if "rule" in x and
                           len(x["rule"]["expr"])==1 and set(x["rule"]["expr"][0]) in ({"drop"},{"reject"})),None)
            operation=["insert","rule",*chain,"position",str(terminal)] if terminal else ["add","rule",*chain]
            run(["nft",*operation,proto,"dport",port,"accept","comment",'"'+tag+'"'])
        return True
    if kind not in ("iptables","ip6tables"):raise Failure("未知防火墙类型。")
    args=["INPUT","-p",proto,"--dport",port,"-m","comment","--comment",tag,"-j","ACCEPT"]
    base=[kind,"-w","5"]
    rc=run(base+["-C",*args],check=False).returncode
    if rc not in (0,1):raise Failure("iptables 查询失败。")
    if remove and rc==0:run(base+["-D",*args])
    if not remove and rc==1:
        # Keep explicit source restrictions ahead of this rule.
        lines=run(base+["-S","INPUT"]).stdout.splitlines()
        rules=[line for line in lines if line.startswith("-A INPUT ")]
        terminal=next((i for i,line in enumerate(rules,1)
                       if re.fullmatch(r"-A INPUT -j (DROP|REJECT)( --reject-with [\w-]+)?",line)),None)
        if terminal:run(base+["-I","INPUT",str(terminal),*args[1:]])
        else:run(base+["-A",*args])
    return True

def sync_firewall(p,m=None):
    # Keep ownership outside snapshots. A restore must reconcile live rules.
    path=ROOT/(".firewall-"+p+".json")
    records=json.loads(path.read_text()) if path.exists() else []
    proto="udp" if p=="hy2" else "tcp"
    port=validate_port(m["port"]) if m else None
    targets=firewall_targets() if m else []
    if m and records and not targets:
        raise Failure("未识别原防火墙，保留归属记录。")
    desired=[]
    def forget(r):
        firewall_rule(r,remove=True)
        records.remove(r)
        write(path,jd(records))
    created=[]
    removed=[]
    try:
        for target in targets:
            current=next((r for r in records if r["target"]==target and r["port"]==port),None)
            r=current or dict(target=target,port=port,proto=proto,tag="Rkit-"+p+"-"+secrets.token_hex(8),
                              priority=1+secrets.randbelow(32767))
            if firewall_rule(r):
                desired.append(r)
                if current is None:
                    r["owned"]=True
                    records.append(r)
                    created.append(r)
                    write(path,jd(records))
        for r in records[:]:
            if r not in desired:
                removed.append(r)
                forget(r)
    except (Failure,OSError,ValueError,KeyError):
        for r in reversed(removed):
            try:
                if firewall_rule(r) and r not in records:
                    records.append(r)
                    write(path,jd(records))
            except (Failure,OSError,ValueError,KeyError):
                print("旧规则恢复失败，请检查 "+str(path))
        for r in reversed(created):
            try:forget(r)
            except (Failure,OSError,ValueError,KeyError):
                print("防火墙回滚未完成，请检查 "+str(path))
        raise
    if not records:path.unlink(missing_ok=True)
    if m:
        if targets:
            print("已检查防火墙 "+" / ".join(" ".join(t) for t in targets)+"。")
            if targets[0][0] in ("nft","iptables","ip6tables"):
                print("原生规则仅在运行时生效，保留前置限制。请检查前置拒绝规则，重启后可在协议菜单重新同步。")
        else:print("未识别到活动的本机过滤规则，未启用防火墙。")

def network_notice(p,m):
    proto="UDP" if p=="hy2" else "TCP"
    print(f"如本机防火墙限制入站，请在主菜单 7 手动放行 {proto}/{m['port']}，并核对云安全组。")
    if p=="hy2" and m.get("hop"):
        lo,hi=m["hop"]
        print(f"云安全组还需允许 UDP/{lo}-{hi}。服务运行时由本机 PREROUTING 重定向，INPUT 按主端口放行。")

def new_install(p):
    if owned(p): raise Failure("已安装，请选择修改或升级。")
    if old_owned(p):raise Failure("检测到旧版托管节点，请先处理原服务。")
    if ext(p): raise Failure("检测到外部已有服务，本脚本不会覆盖。可通过现有服务管理菜单查看及启停。")
    if any(x.exists() or x.is_symlink() for x in (cfgdir(p),bindir(p),unitpath(p))):
        raise Failure("检测到残留文件，为保护数据不覆盖，请人工核查。")
    version=version_select(p)
    if p=="hy2": need("openssl")
    m = collect(p,version)
    transport = "UDP" if p=="hy2" else "TCP"
    print(f"\n{PROTO[p]} 安装确认")
    print(f"地址 {m['server']}\n监听 {transport} {m['port']}")
    print("允许来源 "+"、".join(m["clients"]) if m["clients"] else "允许来源 all")
    if p=="snell":
        print(f"协议版本 V{m['version']}")
    elif p=="hy2":
        print(f"SNI {m['sni']}")
        print("Salamander 已启用" if m.get("obfs") else "Salamander 未启用")
        if m.get("hop"):
            lo,hi=m["hop"]
            print(f"跳跃范围 UDP {lo}-{hi}")
    else:
        print(f"目标站点 {endpoint(m['target'],m['target_port'])}")
    if not confirm("确认安装？"):
        return False
    free_port(m["port"])
    if p=="hy2" and m.get("hop"):
        check_port_range(*m["hop"], ignore_hop=True)
    with tempfile.TemporaryDirectory() as t:
        tmp=Path(t)/BINNAME[p]
        stage_binary(p,CORE_VERSION,tmp)
        if p=="reality":
            m["private"],m["public"]=reality_key(tmp)
            m["uuid"]=str(uuid.uuid4())
            m["shortid"]=secrets.token_hex(8)
        try:
            mkdir(cfgdir(p));mkdir(bindir(p));copy(tmp,binary(p),0o755)
            if p=="hy2":
                make_cert(cfgdir(p),m["sni"])
            write(meta(p),jd(m));write(conf(p),config_text(p,m,cfgdir(p)))
            verify_config(p,binary(p),conf(p))
            install_unit(p)
            start_check(p)
            set_boot_start(service(p),True)
        except (Exception, KeyboardInterrupt):
            run(["systemctl","disable","--now",service(p)],check=False)
            unitpath(p).unlink(missing_ok=True)
            shutil.rmtree(cfgdir(p),ignore_errors=True);shutil.rmtree(bindir(p),ignore_errors=True)
            run(["systemctl","daemon-reload"],check=False)
            raise
    print("安装完成，服务运行中，已启用开机启动。")
    if p=="hy2":
        print("可在 HY2 菜单选 8 修改 UDP 跳跃端口。")
    network_notice(p,m)
    export_nodes([(p,m)])

def require_upgrade(p):
    if read_meta(p).get("core_version") not in (CORE_VERSION,PREVIOUS_CORE["core_version"]) or not managed_unit_matches(p):
        raise Failure("请先在主菜单的「sing-box 核心管理」中检查更新。")


def modify(p):
    if not owned(p): raise Failure("外部安装不自动重写配置。")
    require_upgrade(p)
    m=json.loads(meta(p).read_text());old=m.copy()
    menu_screen(f"{PROTO[p]} · 修改配置")
    print("有效输入将直接保存。")
    print("1. 修改监听端口\n2. 修改认证凭据\n3. 修改访问来源 IP 限制\n4. 协议专属设置\n0. 返回上一级")
    k=menu_choice("01234")
    if k=="1":
        m["port"]=choose_port(m["port"],label="新端口",exclude=m["port"])
    elif k=="2":
        if p=="reality": m["uuid"]=str(input_value("新 UUID",uuid.UUID,str(uuid.uuid4())))
        else:
            m["password"]=secret_input("新密码",snell_psk) if p=="snell" else secret_input("新密码")
    elif k=="3": m["clients"]=client_networks()
    elif k=="4":
        if p=="snell":
            if m["version"]=="6":
                m["mode"]=menu_choice(("default","unshaped","0"),"default / unshaped（0 取消）",m["mode"])
                if m["mode"]=="0":return False
            else:
                m["obfs_mode"]=menu_choice(("none","http","0"),"none / http（0 取消）",m.get("obfs_mode","none"))
                if m["obfs_mode"]=="0":return False
        elif p=="hy2":
            m["obfs"]=secret_input("新 Salamander 密码") if confirm("启用 Salamander") else None
        else:
            m["target"],m["target_port"]=reality_target(m["target"],m["target_port"])
            m["sni"]=m["target"]
    else: return False
    if m==old:
        print("配置未变化。")
        return False
    b=save_snapshot(p);was=is_active(service(p))
    try:
        if was:run(["systemctl","stop",service(p)])
        write(meta(p),jd(m));write(conf(p),config_text(p,m,cfgdir(p)))
        verify_config(p,binary(p),conf(p))
        if was:start_check(p)
    except (Exception, KeyboardInterrupt):
        restore_snapshot(p,b,was,core_version=old["core_version"]);raise
    if old["port"]!=m["port"]:network_notice(p,m)
    print("配置已保存。需要更新客户端时，请选查看节点配置。")
def check_upgrade_config(candidate, path):
    result = run([candidate, "check", "-c", path], check=False)
    if not result.returncode:
        return
    # Decoder diagnostics can include credentials. Only surface a field identifier.
    field = re.search(
        r"""(?:unknown field|missing required field) ["']([a-zA-Z_][a-zA-Z_0-9]*)["']""",
        result.stderr,
    )
    hint = f"请检查字段 {field[1]}。" if field else "请核对新核心要求的字段和取值。"
    raise Failure(f"新核心无法读取 {path.name}。{hint}")


def switch_snell_version():
    p = "snell"
    if not owned(p):
        raise Failure("没有已部署的 Rkit Snell 节点。")
    require_upgrade(p)
    state = read_meta(p)
    version = version_select(p)
    if version == state["version"]:
        return False
    if not confirm(f"切换 Snell 协议至 V{version}？"):
        return False
    core = state["core_version"]
    state["version"] = version
    if version != "6":
        state["mode"] = "default"
    with tempfile.TemporaryDirectory() as directory:
        config = Path(directory) / "config.json"
        write(config, config_text(p, state, cfgdir(p)))
        verify_config(p, binary(p), config)
        snapshot = save_snapshot(p)
        running = is_active(service(p))
        try:
            if running:
                run(["systemctl", "stop", service(p)])
            write(meta(p), jd(state))
            copy(config, conf(p))
            if running:
                start_check(p)
        except (Exception, KeyboardInterrupt):
            restore_snapshot(p, snapshot, running, core_version=core)
            raise
    print("Snell 协议版本已切换，请重新查看客户端配置。")


def update_core():
    protocols = [p for p in PROTO if meta(p).exists()]
    if not protocols:
        print("没有已部署的 Rkit 节点。")
        return
    with tempfile.TemporaryDirectory() as directory:
        work = Path(directory)
        candidate = work / "sing-box"
        stage_binary(protocols[0], CORE_VERSION, candidate)
        previous = {CORE_VERSION: candidate}
        pending = []
        blocked = []
        for p in protocols:
            try:
                for file in (meta(p), conf(p), unitpath(p), binary(p)):
                    trusted_path(file)
                if not owned(p) or not managed_unit_matches(p):
                    raise Failure("请先用兼容的 Rkit 版本整理节点服务配置。")
                state = read_meta(p)
                version = state["core_version"]
                check_upgrade_config(candidate, conf(p))
                rendered = work / f"{p}-generated.json"
                write(rendered, config_text(p, state, cfgdir(p)))
                check_upgrade_config(candidate, rendered)
                if version not in previous:
                    old = work / f"old-{p}"
                    stage_binary(p, version, old)
                    previous[version] = old
                if sha(previous[version]) != sha(binary(p)):
                    raise Failure("现有核心文件与固定资源不一致。")
                print(f"{PROTO[p]}：配置通过（{version} → {CORE_VERSION}）。")
                if version != CORE_VERSION:
                    pending.append((p, meta(p).read_bytes(), state, is_active(service(p))))
            except (Failure, OSError, KeyError, ValueError, TypeError) as error:
                blocked.append(p)
                if isinstance(error, KeyError):
                    field = str(error.args[0])
                    detail = f"缺少字段 {field}。" if re.fullmatch(r"[a-zA-Z_][a-zA-Z_0-9]*", field) else "缺少必要字段。"
                elif isinstance(error, Failure):
                    detail = str(error)
                else:
                    detail = "请检查配置文件、文件权限和字段取值。"
                print(f"{PROTO[p]}：{detail} 请在对应协议的「修改配置」中修正后重试。")
        if blocked:
            print("兼容性检查未通过，本次未更新任何核心。")
            return
        if not pending:
            print("已部署节点均使用当前核心。")
            return
        active = "、".join(PROTO[p] for p, _, _, running in pending if running)
        notice = f"运行中的 {active} 将依次重启。" if active else ""
        if not confirm(f"升级所有待更新的节点到 sing-box {CORE_VERSION}？{notice}"):
            return
        for p, original, state, running in pending:
            save_snapshot(p)
        changed = []
        try:
            for p, original, state, running in pending:
                changed.append((p, original, state, running))
                if running:
                    run(["systemctl", "stop", service(p)])
                copy(candidate, binary(p), 0o755)
                write(meta(p), jd(dict(state, core_version=CORE_VERSION)))
                if running:
                    start_check(p)
        except (Exception, KeyboardInterrupt) as error:
            failures = []
            for p, original, state, running in reversed(changed):
                try:
                    if running:
                        run(["systemctl", "stop", service(p)])
                    copy(previous[state["core_version"]], binary(p), 0o755)
                    write(meta(p), original)
                    if running:
                        start_check(p)
                except Exception:
                    failures.append(PROTO[p])
            if failures:
                raise Failure("核心升级失败，以下节点回滚未完成：" + "、".join(failures)) from error
            raise Failure(f"{PROTO[changed[-1][0]]} 核心升级失败，已恢复所有受影响节点。") from error
        print(f"核心已更新至 sing-box {CORE_VERSION}。")


def check_core_cleanup():
    for protocol in PROTO:
        path = meta(protocol)
        if not path.exists() and not path.is_symlink():
            if unitpath(protocol).exists() or binary(protocol).exists():
                raise Failure(f"{PROTO[protocol]} 仍有服务或核心文件，请先核对节点状态。")
            continue
        trusted_path(path)
        if read_meta(protocol).get("core_version") != CORE_VERSION:
            raise Failure(f"{PROTO[protocol]} 尚未使用当前核心，请先完成升级。")


def clean_old_cores():
    check_core_cleanup()
    pattern = re.compile(r"sing-box-(\d+)\.(\d+)\.(\d+)-rkit\.(\d+)-linux-(?:amd64|arm64|386|armv7)\.tar\.gz")
    current = tuple(map(int, re.findall(r"\d+", CORE_VERSION)))
    candidates = []
    for file in sorted(CACHE.glob("sing-box-*-linux-*.tar.gz")):
        match = pattern.fullmatch(file.name)
        if match and tuple(map(int, match.groups())) < current:
            trusted_path(file)
            candidates.append(file)
    if not candidates:
        print("没有可清理的旧核心缓存。")
        return
    print("请先用客户端逐个测试新核心下的所有已部署节点，确认都能正常使用后再删除。")
    print("以下旧核心下载包将从本机删除。以后需要回滚时，可从项目发布页重新下载。")
    for file in candidates:
        print(f"  {file.name}")
    if not confirm("已测试所有已部署节点，确认正常并继续？", default=False):
        return
    if not confirm(f"再次确认删除这 {len(candidates)} 个旧核心缓存文件？", default=False):
        return
    check_core_cleanup()
    for file in candidates:
        trusted_path(file)
    for file in candidates:
        file.unlink()
    print(f"已清理 {len(candidates)} 个旧核心缓存文件。")


def core_menu():
    while True:
        menu_screen("sing-box 核心管理")
        print("1 更新 sing-box 核心\n2 清理旧核心\n0 返回上一级")
        choice = menu_choice("012")
        if choice == "0":
            return
        try:
            if choice == "1":
                update_core()
            else:
                clean_old_cores()
        except Cancelled:
            continue
        except (Failure, OSError, ValueError, KeyError) as error:
            print(f"未完成：{error}")
        menu_result()


def snell_version(m):
    v=str(m["version"]).split(".")[0]
    if v not in ("4","5","6"):raise Failure("Snell 版本未知，不能生成有效节点。")
    return int(v)

def node_name(p,m):
    return "Snell-v"+str(snell_version(m)) if p=="snell" else {"hy2":"HY2","reality":"VLESS-Reality"}[p]

def certificate_pin(p):
    return fingerprint(cfgdir(p)/"cert.pem").replace(":","").lower()

def mihomo_node(p,m):
    node={"name":node_name(p,m),"type":{"snell":"snell","hy2":"hysteria2","reality":"vless"}[p],
          "server":m["server"],"port":int(m["port"]),"udp":True}
    if p=="snell":
        v=snell_version(m);node.update(psk=m["password"],version=v,reuse=True)
        if m.get("tfo"):node["tfo"]=True
        if v==6:node["mode"]=m.get("mode","default")
        elif m.get("obfs_mode")=="http":node["obfs-opts"]={"mode":"http"}
    elif p=="hy2":
        node.update(password=m["password"],sni=m["sni"],**{"skip-cert-verify":False,"fingerprint":certificate_pin(p)})
        if m.get("obfs"):node.update(obfs="salamander",**{"obfs-password":m["obfs"]})
        if m.get("hop"):node.update(ports=f"{m['hop'][0]}-{m['hop'][1]}",**{"hop-interval":30})
    else:
        node.update(uuid=m["uuid"],network="tcp",tls=True,flow="xtls-rprx-vision",servername=m["sni"],
                    **{"client-fingerprint":"chrome","packet-encoding":"xudp","reality-opts":{"public-key":m["public"],"short-id":m["shortid"]}})
    return node

def mihomo_yaml(nodes):
    # No PyYAML dependency; JSON-quoted string scalars are valid YAML double quoted strings.
    def lines(d,indent):
        for key,val in d.items():
            if isinstance(val,dict):
                yield " "*indent+key+":"
                yield from lines(val,indent+2)
            else:yield " "*indent+key+": "+json.dumps(val,ensure_ascii=False)
    out=["proxies:"]
    for d in nodes:
        vals=list(lines(d,4))
        out.append("  - "+vals[0].lstrip());out.extend(vals[1:])
    return "\n".join(out)

def loon_quote(value):
    text=str(value)
    # Loon documents quoted commas but not embedded quote/backslash escaping.
    if any(ord(c)<32 or ord(c)==127 or c in '"\\' for c in text):
        raise Failure("凭据含 Loon 文档未明确支持的引号、反斜杠或控制字符；请在客户端手工填写或使用 Mihomo。")
    return '"'+text+'"'

def loon_node(p,m):
    h=m["server"];h=f"[{h}]" if ":" in h else h
    common=[h,str(m["port"])]
    if p=="snell":
        v=snell_version(m)
        if v==6:raise Failure("Loon 官方单节点文档仅支持 Snell V4/V5。V6 请改用支持 V6 的 Mihomo，或单独切换 Snell 至 V5。")
        fields=["OpenSnell",*common,"psk="+loon_quote(m["password"]),f"version={v}"]
        if m.get("obfs_mode")=="http":fields.append("obfs=http")
    elif p=="hy2":
        fields=["Hysteria2",*common,loon_quote(m["password"]),f"sni={m['sni']}",
                "skip-cert-verify=false","tls-cert-sha256="+certificate_pin(p)]
        if m.get("obfs"):fields.append("salamander-password="+loon_quote(m["obfs"]))
        if m.get("hop"):fields.extend([f'server-ports="{m["hop"][0]}:{m["hop"][1]}"',"hop-interval=30"])
    else:
        fields=["VLESS",*common,loon_quote(m["uuid"]),"transport=tcp","flow=xtls-rprx-vision",
                "public-key="+loon_quote(m["public"]),"short-id="+m["shortid"],"over-tls=true",
                "sni="+m["sni"],"tls-profile=chrome"]
    return node_name(p,m)+" = "+",".join(fields+["udp=true","block-quic=true"])

def export_nodes(records):
    nodes=[]
    loon=[]
    for protocol,node in records:
        try:
            nodes.append(mihomo_node(protocol,node))
        except (Failure,OSError,KeyError,ValueError) as exc:
            print(f"{PROTO[protocol]} Mihomo 配置不可用：{exc}")
        try:
            loon.append(loon_node(protocol,node))
        except (Failure,OSError,KeyError,ValueError) as exc:
            print(f"{PROTO[protocol]} Loon 配置不可用：{exc}")
    if nodes:
        print("\n=== Mihomo ===\n"+mihomo_yaml(nodes))
    if loon:
        print("\n=== Loon ===\n[Proxy]\n"+"\n".join(loon))


def export_menu(p=None):
    protocols = (p,) if p is not None else tuple(PROTO)
    records = []
    unreadable = []
    for protocol in protocols:
        try:
            if owned(protocol):
                records.append((protocol, read_meta(protocol)))
        except (Failure, OSError, ValueError, KeyError, TypeError):
            unreadable.append(PROTO[protocol])
    if not records:
        if unreadable:
            print("配置无法读取：" + "、".join(unreadable))
        print("没有可查看的 Rkit 节点配置。")
        menu_result()
        return False
    if p is None:
        menu_screen("查看节点配置")
        if unreadable:
            print("已跳过无法读取的节点：" + "、".join(unreadable))
        for index, (protocol, _) in enumerate(records, 1):
            print(f"{index} {PROTO[protocol]}")
        all_option = len(records) + 1
        if len(records) > 1:
            print(f"{all_option} 全部已部署节点")
        print("0 返回上一级")
        option = int(menu_choice(range(all_option + int(len(records) > 1)), "选择节点"))
        if option == 0:
            return False
        if option < all_option:
            records = [records[option-1]]
    menu_screen("节点配置")
    export_nodes(records)
    return True


def nft_owned_table(name, definition=None):
    """Claim only a newly created table. Refuse deletion on any rule drift."""
    receipt = ROOT/(".table-"+name)
    if not definition and not receipt.exists():
        return
    need("nft")
    def inspect():
        body=run(["nft","-n","list","table","inet",name]).stdout
        return hashlib.sha256(body.encode()).hexdigest()
    tables=run(["nft","list","tables"]).stdout.splitlines()
    present=f"table inet {name}" in tables
    if present:
        if not receipt.is_file() or receipt.read_text().splitlines()[0:1]!=[inspect()]:
            raise Failure(f"表 {name} 归属不明或规则已变化，保留并停止操作。")
        if definition:
            if receipt.read_text().splitlines()[1:]!=[hashlib.sha256(definition.encode()).hexdigest()]:
                raise Failure("已保存的规则与当前配置不同，请核对后重启该节点。")
            return
        run(["nft","delete","table","inet",name])
    receipt.unlink(missing_ok=True)
    if not definition:
        return
    # Exclusive creation prevents appending to a foreign table.
    marker=secrets.token_hex(16)
    rules=f'create table inet {name} {{ comment "Rkit-{marker}"; }}\n'+definition
    with tempfile.TemporaryDirectory() as tmp:
        f=Path(tmp)/"table.nft"
        write(f,rules)
        check=run(["nft","-c","-f",f],check=False)
        if check.returncode:
            raise Failure(f"nft 规则检查失败：{check.stderr[:500]}")
        run(["nft","-f",f])
    write(receipt,inspect()+"\n"+hashlib.sha256(definition.encode()).hexdigest())


def hopping_rules(m):
    if not m.get("hop"):return None
    lo,hi=map(validate_port,m["hop"])
    port=validate_port(m["port"])
    if lo>hi or lo<=port<=hi:
        raise Failure("无效跳跃范围。")
    return (f"table inet shv_hy2 {{ chain prerouting {{ type nat hook prerouting priority dstnat; "
            f"policy accept; udp dport {lo}-{hi} redirect to :{port}; }}\n}}\n")


def apply_hop(remove=False):
    if not meta("hy2").exists():return
    nft_owned_table("shv_hy2",None if remove else hopping_rules(read_meta("hy2")))


def source_table(p,m):
    if not m.get("clients"):return None
    proto="udp" if p=="hy2" else "tcp"
    match=f"{proto} dport {validate_port(m['port'])}"
    lines=[f"table inet rkit_src_{p} {{ chain inbound {{ type filter hook input priority -10; policy accept;"]
    for cidr in m["clients"]:
        network=ipaddress.ip_network(cidr)
        family="ip" if network.version==4 else "ip6"
        lines.append(f"{match} {family} saddr {network} return;")
    lines.append(f"{match} drop; }}\n}}")
    return "\n".join(lines)+"\n"


def network_hook(p,up):
    # systemd invokes this independently of the interactive manager's lock.
    with open(ROOT/(".network-"+p+".lock"),"a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        m=read_meta(p)
        name="rkit_src_"+p
        error=ROOT/(".network-"+p+".error")
        try:
            if up:
                nft_owned_table(name,source_table(p,m))
                if p=="hy2":apply_hop()
            else:
                if p=="hy2":apply_hop(remove=True)
                nft_owned_table(name)
            error.unlink(missing_ok=True)
        except Exception as exc:
            write(error,f"{type(exc).__name__}: network sync failed\n")
            raise


def read_hopping_range(node, installing=False):
    hint = "回车跳过" if installing else "0 取消本次修改"
    while True:
        first = prompt(f"UDP 跳跃起始端口（{hint}）")
        if (installing and not first) or first == "0":
            return None
        try:
            lo = validate_port(first)
            hi = input_value("UDP 跳跃结束端口",validate_port)
            if hi < lo:
                raise Failure("结束端口不能小于起始端口。")
            if lo <= node["port"] <= hi:
                raise Failure("跳跃范围不能包含主端口。")
        except Cancelled:
            return None
        except Failure as exc:
            print(f"{exc} 请重新输入跳跃范围。")
            continue
        need("nft")
        used_ports = listening()
        try:
            check_port_range(lo, hi, ignore_hop=True, used_ports=used_ports)
        except PortConflict as exc:
            print(f"{exc} 请重新输入跳跃范围。")
            continue
        table = run(["nft", "list", "table", "inet", "shv_hy2"], check=False)
        if table.returncode == 0 and not node.get("hop_owned"):
            raise Failure("存在同名 nft 表，不覆盖。")
        return [lo, hi]


def set_hopping():
    p="hy2"
    if not owned(p):raise Failure("需要脚本管理的 HY2。")
    require_upgrade(p)
    m = read_meta(p)
    menu_screen("HY2 UDP 跳跃端口")
    current = m.get("hop")
    print(f"当前范围 UDP {current[0]}-{current[1]}" if current else "当前未配置跳跃范围。")
    print("1 设置或修改跳跃范围")
    if current:
        print("2 关闭端口跳跃")
    print("0 返回上一级")
    choice = menu_choice("012" if current else "01")
    if choice == "0":
        return False
    if choice == "1":
        selected = read_hopping_range(m)
        if selected is None or selected == current:
            return False
        m["hop"] = selected
        m["hop_owned"] = True
    else:
        m["hop"] = None
    b=save_snapshot(p);was=is_active(service(p))
    try:
        # Stop first so old rules are removed by the old metadata.
        if was:run(["systemctl","stop",service(p)])
        else:apply_hop(remove=True)
        write(meta(p),jd(m))
        if was:start_check(p)
    except (Exception, KeyboardInterrupt):
        restore_snapshot(p,b,was,core_version=m["core_version"]);raise
    network_notice(p,m)
    if m.get("hop"):
        lo,hi=m["hop"]
        print(f"已保存 UDP 跳跃范围 {lo}-{hi}。")
        if not was:
            print("HY2 当前已停止，启动服务后才会启用跳跃规则。")
    else:
        print("已关闭 UDP 端口跳跃。")
    print("更新客户端时，请选查看节点配置。")

def uninstall(p):
    if not owned(p):raise Failure("只能删除 Rkit 托管的节点配置。")
    require_upgrade(p)
    if not confirm(f"删除 {PROTO[p]} 节点配置？将取消开机启动、停止服务并保留备份。"):return False
    delete_node(p)


def delete_node(p):
    b=save_snapshot(p)
    unit=service(p)
    try:
        set_boot_start(unit,False)
    except (Failure,OSError) as exc:
        raise Failure(f"取消开机启动未完成，服务和节点配置已保留。原因：{exc}") from exc
    stopped=run(["systemctl","stop",unit],check=False)
    if is_active(unit):
        raise Failure("服务仍在运行，删除未完成。已取消开机启动，节点配置已保留。")
    if stopped.returncode:
        print("停止命令报告错误，服务已不在运行。正在重试清理网络规则。")
    try:
        network_hook(p,False)
    except (Failure,OSError,ValueError,KeyError) as exc:
        raise Failure(f"服务已停止，删除未完成。已取消开机启动，节点配置已保留，可以重试删除。原因：{exc}") from exc
    unitpath(p).unlink(missing_ok=True);run(["systemctl","daemon-reload"])
    shutil.rmtree(cfgdir(p));shutil.rmtree(bindir(p))
    if owned(p) or is_active(service(p)):
        raise Failure("删除后仍检测到托管服务，请检查 systemd 状态。")
    print(f"{PROTO[p]} 节点配置已删除，开机启动已取消。备份保留在 {b}")

def check_rkit_shortcut():
    if not (SHORTCUT.exists() or SHORTCUT.is_symlink()):
        return False
    trusted_path(SHORTCUT)
    if not SHORTCUT.read_bytes().startswith(MANAGER_HEADER):
        raise Failure(f"{SHORTCUT} 不属于 Rkit，未删除。")
    return True


def uninstall_rkit():
    menu_screen("卸载本脚本服务并删除所有节点")
    check_rkit_shortcut()
    owns_bbr_service()
    bbr_saved()
    if (UNIT / ADS_TIMER).exists() or (UNIT / ADS_SERVICE).exists():
        check_ads_units()
    nodes = []
    for protocol in PROTO:
        if owned(protocol):
            require_upgrade(protocol)
            nodes.append(protocol)
        elif old_owned(protocol) or any(
            path.exists() or path.is_symlink()
            for path in (unitpath(protocol),cfgdir(protocol),bindir(protocol))
        ) or is_active(service(protocol)):
            raise Failure(f"{PROTO[protocol]} 存在旧版或残留管理文件，请先核对该节点。")
    print("将删除的节点：" + ("、".join(PROTO[p] for p in nodes) if nodes else "无"))
    print("会取消节点开机启动、停止服务，并撤销 Rkit 的 BBR 开机设置。备份、外部服务和防火墙放行规则会保留。")
    if not confirm("确定卸载 Rkit 和以上节点？"):
        return False
    if menu_choice(("y","n"),"再次确认，必须输入 y 才会删除 [y/n]") != "y":
        return False
    for protocol in nodes:
        try:
            delete_node(protocol)
        except (Failure,OSError,ValueError,KeyError) as exc:
            raise Failure(f"{PROTO[protocol]} 未完全清理，Rkit 命令已保留，可检查后重试。{exc}") from exc
    remove_bbr_boot()
    if (UNIT / ADS_TIMER).exists() or (UNIT / ADS_SERVICE).exists():
        remove_ads_timer()
    ads_policy_path().unlink(missing_ok=True)
    if check_rkit_shortcut():
        alias = SHORTCUT.with_name("rkit")
        if lowercase_shortcut_owned(alias):
            alias.unlink()
        SHORTCUT.unlink()
    print("Rkit 和托管节点已卸载。若保留了手动下载的脚本副本，可自行删除。")
    return True


def cleanup_menu():
    while True:
        menu_screen("删除已部署节点")
        nodes = [p for p in PROTO if owned(p)]
        if not nodes:
            print("没有可清理的 Rkit 节点。")
        for index, p in enumerate(nodes, 1):
            print(index, PROTO[p])
        print("0 返回上一级")
        choice = menu_choice(range(len(nodes)+1),"选择要清理的节点","0")
        if choice == "0":
            return
        if choice.isascii() and choice.isdecimal() and 1 <= int(choice) <= len(nodes):
            try:
                if uninstall(nodes[int(choice)-1]) is False:
                    continue
            except (Failure, OSError, ValueError, KeyError) as exc:
                print("清理未完成："+str(exc))
            menu_result()


def print_status_box(rows):
    def width(text):
        return sum(0 if unicodedata.combining(char) else
                   2 if unicodedata.east_asian_width(char) in ("W","F") else 1
                   for char in text)

    inner = max(width(text) for text, _ in rows)
    color = sys.stdout.isatty() and os.environ.get("TERM") not in (None,"","dumb") and "NO_COLOR" not in os.environ
    line = "─" * (inner+2)
    print("┌"+line+"┐")
    for index,(text,state) in enumerate(rows):
        padding = " " * (inner-width(text))
        if color and state in ("运行中","仍在运行"):
            text = text.replace(state,"\033[32m"+state+"\033[0m",1)
        print("│ "+text+padding+" │")
        if index == 0:
            print("├"+line+"┤")
    print("└"+line+"┘")


def protocol_status(p):
    try:
        managed = owned(p)
        if managed or old_owned(p):
            node = read_meta(p)
            state = "运行中" if is_active(service(p)) else "已停止"
            transport = "UDP" if p == "hy2" else "TCP"
            port = validate_port(node["port"])
            suffix = ""
            if p == "hy2" and node.get("hop"):
                lo, hi = map(validate_port, node["hop"])
                suffix = f" · 跳跃 {lo}–{hi}"
            if managed:
                return f"{state}（Rkit）  {transport} {port}{suffix}", state, None
            return f"{state}（旧版托管）  {transport} {port}", state, "请用原版本管理"
        if external := ext(p):
            unit = external[0]
            state = "运行中" if is_active(unit) else "已停止"
            return f"{state}（外部服务）", state, f"服务 {unit}"
        if any(path.exists() or path.is_symlink() for path in (unitpath(p), cfgdir(p), bindir(p))):
            state = "仍在运行" if is_active(service(p)) else "已停止"
            return f"安装残留（{state}）", state, None
    except (Failure, OSError, ValueError, KeyError, TypeError):
        return "状态无法读取", None, "请检查节点配置和服务状态。"
    return "未安装", None, None


def status():
    rows = [("协议状态", None)]
    for protocol, name in PROTO.items():
        text, state, detail = protocol_status(protocol)
        rows.append((f"{name:<22} {text}", state))
        if detail:
            rows.append((f"{'':23}{detail}", None))
        if (ROOT/f".network-{protocol}.error").exists():
            rows.append((f"{'':23}网络规则同步失败，可在协议菜单重试。", None))
    print_status_box(rows)


def action(p):
    e=ext(p);u=service(p) if ownership(p) else e[0] if e else None
    if not u:raise Failure("未安装。")
    while True:
        menu_screen(f"{PROTO[p]} · 服务与日志")
        print("1 启动\n2 停止\n3 重启\n4 状态\n5 日志\n0 返回上一级")
        k=menu_choice("012345")
        if k=="0":
            return
        try:
            cmd={"1":("start","启动"),"2":("stop","停止"),"3":("restart","重启")}
            if k in cmd:
                operation, label = cmd[k]
                if not confirm(f"确认{label} {PROTO[p]} 服务（{u}）？"):
                    continue
                run(["systemctl",operation,u])
                if k in ("1","3") and not is_active(u):raise Failure("启动失败，查看日志。")
                print("服务运行中。" if is_active(u) else "服务已停止。")
            elif k=="4":
                menu_screen("服务状态")
                run(["systemctl","status","--no-pager",u],check=False,capture=False)
            elif k=="5":
                menu_screen("服务日志")
                run(["journalctl","-u",u,"-n","80","--no-pager"],check=False,capture=False)
        except (Failure,OSError) as exc:
            print(f"服务操作未完成：{exc}")
        menu_result()


def restore_menu(p):
    installed=owned(p)
    if not installed and (old_owned(p) or ext(p) or any(x.exists() for x in (cfgdir(p),bindir(p),unitpath(p)))):
        raise Failure("发现外部或残留安装，不覆盖。")
    root=BACKUP/p
    def compatible(d):
        try:return d.is_dir() and not d.is_symlink() and snapshot_index(p,d).is_file()
        except (OSError,ValueError):return False
    choices=sorted((d for d in root.iterdir() if compatible(d)),reverse=True) if root.is_dir() else []
    if not choices:raise Failure("没有 sing-box 版备份。")
    menu_screen(f"{PROTO[p]} · 恢复备份")
    for i,d in enumerate(choices,1):print(i,d.name)
    k=int(menu_choice(range(len(choices)+1),"编号（0 返回上一级）","0"))
    if not 1<=k<=len(choices):return False
    d=choices[k-1];data=snapshot_meta(p,d)
    free_port(data["port"],exclude=configured_port(p),ignore_hop=(p=="hy2"))
    if p=="hy2" and data.get("hop"):
        lo, hi = map(validate_port, data["hop"])
        if lo > hi or lo <= validate_port(data["port"]) <= hi:
            raise Failure("备份跳跃范围无效。")
        check_port_range(lo, hi, ignore_hop=True)
    if not confirm("恢复所选备份并仅替换当前协议？"):return False
    if installed:require_upgrade(p)
    previous_version=read_meta(p)["core_version"] if installed else CORE_VERSION
    undo=save_snapshot(p) if installed else None;was=is_active(service(p)) if installed else True
    try:
        restore_snapshot(p,d,was)
        if not installed:set_boot_start(service(p),True)
    except (Exception, KeyboardInterrupt):
        if undo:restore_snapshot(p,undo,was,core_version=previous_version)
        else:
            run(["systemctl","disable","--now",service(p)],check=False)
            unitpath(p).unlink(missing_ok=True);run(["systemctl","daemon-reload"],check=False)
            shutil.rmtree(cfgdir(p),ignore_errors=True);shutil.rmtree(bindir(p),ignore_errors=True)
        raise
    network_notice(p,data)

def menu_protocol(p):
    while True:
        menu_screen(PROTO[p])
        text, _, detail = protocol_status(p)
        print(f"节点状态：{text}")
        if detail:
            print(detail)
        if p == "snell":
            print("Snell V5 兼容 V4 TCP，不支持 V5 QUIC。V6 请使用支持该版本的客户端。")
            if "（Rkit）" in text:
                try:
                    print(f"当前协议版本：V{snell_version(read_meta(p))}")
                except (Failure, OSError, ValueError, KeyError, TypeError):
                    print("当前协议版本无法读取。")
        print("1 安装\n2 查看节点配置\n3 修改配置\n4 服务与日志\n5 备份\n6 恢复\n7 删除节点配置")
        if p=="hy2":
            print("8 设置 UDP 跳跃端口")
        sync_option = "9" if p=="hy2" else "8"
        print(f"{sync_option} 同步节点网络规则")
        if p=="snell":
            print("9 切换 Snell 协议版本")
        print("0 返回上一级")
        k=menu_choice(range(9 if p=="reality" else 10))
        try:
            if k=="1":
                if new_install(p) is False:continue
            elif k=="2":
                if export_menu(p):return True
                continue
            elif k=="3":
                if modify(p) is False:continue
            elif k=="4":
                action(p)
                continue
            elif k=="5":print("备份："+str(save_snapshot(p)))
            elif k=="6":
                if restore_menu(p) is False:continue
            elif k=="7":
                if uninstall(p) is False:continue
            elif k=="8" and p=="hy2":
                if set_hopping() is False:continue
            elif k==sync_option:
                if not owned(p):raise Failure("只同步本脚本管理的节点。")
                require_upgrade(p)
                network_hook(p,is_active(service(p)))
                network_notice(p,read_meta(p))
            elif k=="9" and p=="snell":
                if switch_snell_version() is False:continue
            elif k=="0":return
        except Cancelled:
            continue
        except (Failure,OSError,ValueError,KeyError,configparser.Error) as e:print("未完成："+str(e))
        menu_result()
BBR_FILE = Path("/etc/sysctl.d/99-zz-rkit-bbr.conf")
BBR_UNIT = "rkit-bbr.service"
TCP_CC = "net.ipv4.tcp_congestion_control"
TCP_AVAILABLE = "net.ipv4.tcp_available_congestion_control"


def tcp_value(key):
    return run(["sysctl", "-n", key]).stdout.strip()


QDISC = "net.core.default_qdisc"


def bbr_config(previous, target):
    cc, queue = previous
    return (f"# Rkit TCP previous={cc} queue={queue}\n"
            f"{QDISC} = {target[1]}\n{TCP_CC} = {target[0]}\n")


def bbr_saved():
    if BBR_FILE.is_symlink() or (BBR_FILE.exists() and not BBR_FILE.is_file()):
        raise Failure(f"拒绝修改非普通文件 {BBR_FILE}")
    if not BBR_FILE.exists():
        return None
    data = BBR_FILE.read_text()
    name = r"([a-zA-Z0-9_-]+)"
    match = re.fullmatch(
        rf"# Rkit TCP previous={name} queue={name}\n"
        rf"net\.core\.default_qdisc = {name}\nnet\.ipv4\.tcp_congestion_control = {name}\n", data)
    if match:
        cc, queue, new_queue, new_cc = match.groups()
        return (cc, queue), (new_cc, new_queue)
    # Earlier local builds only managed the TCP setting.
    old = re.fullmatch(rf"# Rkit TCP previous={name}\nnet\.ipv4\.tcp_congestion_control = {name}\n", data)
    if old:
        queue = tcp_value(QDISC)
        return (old[1], queue), (old[2], queue)
    raise Failure(f"{BBR_FILE} 内容不属于 Rkit 或已修改，未覆盖。")


def bbr_values():
    return tcp_value(TCP_CC), tcp_value(QDISC)


def bbr_service_text():
    return (
        "[Unit]\nDescription=Rkit boot TCP settings\nAfter=systemd-modules-load.service systemd-sysctl.service\n"
        "ConditionPathExists="+str(BBR_FILE)+"\n"
        "[Service]\nType=oneshot\nNoNewPrivileges=yes\n"
        "ExecStartPre=-/usr/bin/env modprobe tcp_bbr\n"
        "ExecStartPre=-/usr/bin/env modprobe sch_fq\n"
        "ExecStart=/usr/bin/env sysctl -p "+str(BBR_FILE)+"\n"
        "[Install]\nWantedBy=multi-user.target\n"
    )


def owns_bbr_service():
    unit = UNIT/BBR_UNIT
    if not (unit.exists() or unit.is_symlink()):
        return False
    if unit.is_symlink() or not unit.is_file() or unit.read_text() != bbr_service_text():
        raise Failure(f"{unit} 已存在且不属于 Rkit，未覆盖。")
    return True


def ensure_bbr_boot():
    existing = owns_bbr_service()
    if not existing:
        write(UNIT/BBR_UNIT,bbr_service_text(),0o644)
    try:
        if not existing:
            run(["systemctl","daemon-reload"])
        set_boot_start(BBR_UNIT,True)
    except (Failure,OSError,KeyboardInterrupt):
        if not existing:
            run(["systemctl","disable",BBR_UNIT],check=False)
            (UNIT/BBR_UNIT).unlink(missing_ok=True)
            run(["systemctl","daemon-reload"],check=False)
        raise


def remove_bbr_boot():
    saved = bbr_saved()
    if owns_bbr_service():
        set_boot_start(BBR_UNIT,False)
        run(["systemctl","stop",BBR_UNIT])
        (UNIT/BBR_UNIT).unlink()
        run(["systemctl","daemon-reload"])
    if saved:
        BBR_FILE.unlink()


def bbr_status():
    current = bbr_values()
    state = "已开启" if current[0] == "bbr" else "未开启"
    print(f"BBR 默认状态：{state} | TCP 算法：{current[0]} | 默认队列：{current[1]}")
    print("内核已注册算法：" + tcp_value(TCP_AVAILABLE))
    saved = bbr_saved()
    if saved:
        print("Rkit 持久化设置：" + " + ".join(saved[1]) + "，原设置：" + " + ".join(saved[0]))
        state = run(["systemctl","show","-p","UnitFileState","--value",BBR_UNIT],check=False).stdout.strip()
        print("Rkit 开机应用：" + ("已启用" if state=="enabled" else "未启用"))
        if current != saved[1]:
            print("当前值与 Rkit 设置不同，请检查其他 sysctl 配置。")
    else:
        print("Rkit 未设置持久化规则。")


def apply_bbr(current, target, baseline):
    previous = BBR_FILE.read_bytes() if BBR_FILE.exists() else None
    changed = []
    written = False
    try:
        for key, before, after in ((QDISC, current[1], target[1]), (TCP_CC, current[0], target[0])):
            if before == after:
                continue
            changed.append((key, before, after))
            run(["sysctl","-w",f"{key}={after}"])
            if tcp_value(key) != after:
                raise Failure(f"内核未应用 {key}={after}。")
        write(BBR_FILE,bbr_config(baseline,target),0o644)
        written = True
        ensure_bbr_boot()
    except (Failure,OSError,KeyboardInterrupt):
        failed = []
        if written:
            try:
                if previous is None:
                    BBR_FILE.unlink(missing_ok=True)
                else:
                    write(BBR_FILE,previous,0o644)
            except OSError:
                failed.append(str(BBR_FILE))
        for key, before, after in reversed(changed):
            try:
                if tcp_value(key) == after:
                    run(["sysctl","-w",f"{key}={before}"])
                if tcp_value(key) != before:
                    failed.append(key)
            except (Failure,OSError):
                failed.append(key)
        if failed:
            raise Failure("回滚未完成，请核对 " + ", ".join(failed))
        raise


def set_bbr(enable):
    current = bbr_values()
    saved = bbr_saved()
    if saved and current != saved[1]:
        raise Failure(f"系统设置已变化，请先核对 {BBR_FILE} 和其他 sysctl 配置。")
    if not all(re.fullmatch(r"[a-zA-Z0-9_-]+", value) for value in current):
        raise Failure("无法识别当前算法或队列。")
    available = tcp_value(TCP_AVAILABLE).split()
    fallback = "cubic" if "cubic" in available else "reno"
    if enable:
        target = ("bbr", "fq")
    elif saved and current[0] == "bbr":
        target = (fallback if saved[0][0] == "bbr" else saved[0][0], saved[0][1])
    elif current[0] == "bbr":
        target = (fallback, current[1])
    else:
        target = current
    baseline = saved[0] if saved else current
    if not confirm(f"应用 {' + '.join(target)} 并设置开机生效？"):
        return
    if target[0] not in available and target[0] == "bbr":
        need("modprobe")
        run(["modprobe", "tcp_bbr"])
        available = tcp_value(TCP_AVAILABLE).split()
    if target[0] not in available:
        raise Failure(f"内核未注册 {target[0]}，未更改默认算法。")
    if current[1] != "fq" and target[1] == "fq" and shutil.which("modprobe"):
        # FQ may also be built into the kernel. Verify the actual sysctl below.
        run(["modprobe", "sch_fq"], check=False)
    if bbr_values() != current or bbr_saved() != saved:
        raise Failure("确认期间系统配置已改变，取消操作。")
    apply_bbr(current, target, baseline)
    print("已应用默认设置并验证开机服务已启用。")
    bbr_status()


def bbr_menu():
    while True:
        menu_screen("BBR 加速管理")
        try:
            need("sysctl")
            bbr_status()
        except (Failure, OSError, UnicodeError) as exc:
            print(f"无法读取 BBR 状态：{exc}")
        print("\n1 刷新状态\n2 开启原版 BBR + FQ（推荐）\n3 关闭 BBR\n0 返回上一级")
        choice = menu_choice("0123")
        if choice == "0":
            return
        if choice == "1":
            continue
        try:
            need("sysctl")
            set_bbr(choice == "2")
        except (Failure, OSError, UnicodeError) as exc:
            print(f"BBR 操作未完成：{exc}")
        menu_result()


def timezone_menu():
    zone = "Asia/Shanghai"
    query = ["timedatectl", "show", "--property=Timezone", "--value"]
    current = run(query).stdout.strip()
    feedback = ""
    while True:
        menu_screen("时区设置")
        print(f"当前时区：{current}")
        local_time = run(["env", "-u", "TZ", "date", "+%Y-%m-%d %H:%M:%S %Z (%z)"]).stdout.strip()
        print(f"当前本地时间：{local_time}")
        if feedback:
            print(feedback)
        print(f"1 设为北京时间（{zone}）\n0 返回上一级")
        if menu_choice("01") == "0":
            return
        if current == zone:
            feedback = f"当前已是北京时间（{zone}）。"
            continue
        if not confirm(f"将本机时区改为 {zone}？"):
            feedback = "已取消设置。"
            continue
        try:
            run(["timedatectl", "set-timezone", zone])
            current = run(query).stdout.strip()
            if current != zone:
                raise Failure("系统未应用新时区。")
        except Failure as error:
            feedback = f"时区设置未完成：{error}"
        else:
            feedback = f"设置成功，时区已生效（{zone}）。"


def return_route_test():
    targets = (
        ("广州电信", "14.215.116.1"), ("上海电信", "202.96.209.133"),
        ("厦门电信", "117.28.254.129"), ("重庆联通", "113.207.25.138"),
        ("成都联通", "119.6.6.6"), ("上海移动", "120.204.197.126"),
        ("成都移动", "183.221.253.100"), ("成都教育网", "202.112.14.151"),
    )
    tracepath = not shutil.which("traceroute")
    if tracepath and not shutil.which("tracepath"):
        raise Failure("缺少 traceroute 或 tracepath，请通过系统包管理器安装后重试。")
    print("从本机追踪到以下 IPv4 目标。星号表示该跳未回应探测。", flush=True)
    for name, target in targets:
        print(f"\n{name}  {target}", flush=True)
        command = (["tracepath", "-4", "-n", "-m", "24", target] if tracepath else
                   ["traceroute", "-4", "-n", "-q", "1", "-w", "1", "-m", "24", target])
        try:
            result = run(command, capture=False, check=False, timeout=35)
        except Failure as error:
            print(error)
            continue
        if result.returncode:
            print(f"{name}：探测未完成。")


def main():
    parser=argparse.ArgumentParser(description="Snell / HY2 / VLESS REALITY 独立三协议管理")
    parser.add_argument("--status",action="store_true");parser.add_argument("--apply-hopping",action="store_true")
    parser.add_argument("--remove-hopping",action="store_true");parser.add_argument("--version",action="version",version=VERSION)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--network-up",choices=PROTO)
    mode.add_argument("--network-down",choices=PROTO)
    mode.add_argument("--test-ipv6-egress", action="store_true")
    mode.add_argument("--refresh-ads", action="store_true")
    mode.add_argument("--serve-ad-records", nargs=2, metavar=("PROTOCOL", "CONFIG"), help=argparse.SUPPRESS)
    a=parser.parse_args();os.umask(0o077)
    if a.serve_ad_records:
        protocol, config_path = a.serve_ad_records
        if protocol not in PROTO:
            raise Failure("未知的节点协议。")
        sys.exit(serve_with_ad_records(protocol, config_path))
    root_required()
    if a.test_ipv6_egress:
        test_ipv6_egress()
        return
    if a.network_up or a.network_down:
        network_hook(a.network_up or a.network_down, bool(a.network_up))
        return
    if a.apply_hopping or a.remove_hopping:apply_hop(a.remove_hopping);return
    if a.status:status();return
    with open("/run/lock/shv-proxy.lock","a") as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise Failure("已有管理脚本正在运行，请勿同时修改。")
        if a.refresh_ads:
            refresh_ads_if_due()
            return
        try:
            if install_shortcut():
                print("正在打开本机已安装的新版 Rkit。", flush=True)
                return True
            refresh_service_helpers()
        except (Failure,OSError) as e:
            print(f"快捷命令或现有节点钩子更新失败。{e}")
            menu_result()
        while True:
            menu_screen(f"Rkit {VERSION}")
            print()
            status()
            print("\n操作菜单")
            print("1 Snell\n2 Hysteria2\n3 VLESS REALITY\n4 查看节点配置（Mihomo / Loon）\n5 BBR 加速管理\n6 删除已部署节点\n7 防火墙管理\n8 sing-box 核心管理\n9 IPv6 出口白名单\n10 时区设置\n11 检测回程路由\n12 广告域名拦截\n13 更新本脚本\n14 卸载本脚本服务并删除所有节点\n0 退出")
            k=menu_choice(range(15))
            if k=="0":return
            if k in ("1","2","3"):
                if menu_protocol(tuple(PROTO)[int(k)-1]):return
            elif k=="5":bbr_menu()
            elif k=="7":firewall_menu()
            elif k=="8":core_menu()
            elif k=="9":ipv6_egress_menu()
            elif k in ("4","6","10","11","12","13","14"):
                try:
                    if k=="4":
                        if export_menu():return
                    elif k=="6":cleanup_menu()
                    elif k=="10":timezone_menu()
                    elif k=="11":
                        menu_screen("检测回程路由")
                        return_route_test()
                        menu_result()
                    elif k=="12":ads_menu()
                    elif k=="13":
                        menu_screen("更新本脚本")
                        if update_manager():
                            return True
                        menu_result()
                    elif uninstall_rkit():return
                except Cancelled:
                    continue
                except (Failure,OSError,ValueError,KeyError,configparser.Error) as e:
                    print("操作失败："+str(e))
                    menu_result()
if __name__=="__main__":
    try:
        if main():
            os.execv(sys.executable, [sys.executable, "-I", str(SHORTCUT)])
    except (Failure,ValueError,OSError) as e:print("未完成："+str(e),file=sys.stderr);sys.exit(1)
    except (KeyboardInterrupt,EOFError):print("\n已退出。");sys.exit(130)

