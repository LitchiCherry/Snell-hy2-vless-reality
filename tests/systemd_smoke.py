"""Exercise production units only on a disposable, dedicated Actions runner."""
import importlib.util
import os
from pathlib import Path
import secrets
import sys
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("manager", Path(__file__).resolve().parents[1]/"proxy.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

if __name__ == "__main__":
    if os.environ.get("RKIT_DISPOSABLE_RUNNER")!="ubuntu-24.04" or os.geteuid():
        raise SystemExit("Disposable Ubuntu 24.04 runner only")
    m.root_required()
    m.ASSET_DIR = Path(sys.argv[1]).resolve()
    for p in ("snell","hy2","reality"):
        if any(f.exists() for f in (m.cfgdir(p),m.unitpath(p),m.bindir(p))):
            raise SystemExit("test requires a clean machine")
        def collect(proto,exe,version):
            info=dict(backend="sing-box",version=version,core_version=m.CORE_VERSION,
                      port={"snell":39171,"hy2":39172,"reality":39173}[proto],
                      password=secrets.token_urlsafe(24),listen="127.0.0.1",server="127.0.0.1",
                      sni="localhost",mode="default",clients=["127.0.0.1/32"])
            if proto=="reality":
                info["private"],info["public"]=m.reality_key(exe)
                info.update(target="localhost",target_port=443,uuid=str(m.uuid.uuid4()),shortid=secrets.token_hex(8))
            if proto=="hy2":
                for n in (39174,39175):m.free_port(n)
                info.update(hop=[39174,39175],hop_owned=True)
            return info
        unit=m.service(p)
        with patch.object(m,"collect",side_effect=collect),patch.object(m,"confirm",return_value=True),patch.object(m,"prompt",return_value="6"):
            try:
                m.new_install(p)
                pid=int(m.run(["systemctl","show",unit,"-p","MainPID","--value"]).stdout)
                uid=Path(f"/proc/{pid}").stat().st_uid
                assert uid!=0
                snapshot=m.save_snapshot(p)
                m.run(["systemctl","stop",unit])
                assert not (m.ROOT/(".table-rkit_src_"+p)).exists()
                if p=="hy2":assert not (m.ROOT/".table-shv_hy2").exists()
                m.restore_snapshot(p,snapshot)
                assert m.is_active(unit)
                m.uninstall(p)
                print("PASS: non-root, stop cleanup, verified restore, uninstall",p)
            except Exception:
                m.run(["journalctl","--no-pager","-u",unit,"-n","30"],check=False,capture=False)
                raise
