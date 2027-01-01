"""Exercise production units only on a disposable, dedicated Actions runner."""
import importlib.util
import os
from pathlib import Path
import secrets
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

spec = importlib.util.spec_from_file_location("manager", Path(__file__).resolve().parents[1]/"proxy.py")
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)

def check_core_upgrade(protocol, unit):
    old = m.PREVIOUS_CORE["core_version"]
    with TemporaryDirectory() as directory:
        candidate = Path(directory) / "previous"
        m.stage_binary(protocol, old, candidate)
        m.run(["systemctl", "stop", unit])
        state = m.read_meta(protocol)
        state["core_version"] = old
        m.write(m.meta(protocol), m.jd(state))
        m.copy(candidate, m.binary(protocol), 0o755)
        previous_digest = m.sha(candidate)
        m.start_check(protocol)

    start = m.start_check

    def fail_new_start(proto):
        if m.read_meta(proto)["core_version"] == m.CORE_VERSION:
            raise m.Failure("injected new core startup failure")
        return start(proto)

    with patch.object(m, "start_check", side_effect=fail_new_start):
        try:
            m.update_core()
        except m.Failure as error:
            assert "已恢复所有受影响节点" in str(error)
        else:
            raise AssertionError("failed upgrade did not raise")
    assert m.read_meta(protocol)["core_version"] == old
    assert m.sha(m.binary(protocol)) == previous_digest
    assert m.is_active(unit)
    m.update_core()
    assert m.read_meta(protocol)["core_version"] == m.CORE_VERSION
    assert m.is_active(unit)
    print("PASS: failed upgrade restored old core and service, then successful upgrade")

def check_egress_migration(protocol, unit):
    path = m.conf(protocol)
    legacy = m.legacy_egress_config(m.json.loads(path.read_text()))
    m.write(path, m.jd(legacy))
    policy = {"local": m.parse_egress_rules("DOMAIN,gspe1-ssl.ls.apple.com"), "sources": {}}
    # External IPv6 reachability is tested separately. Here systemd must
    # accept the real generated config and load it after a fresh start.
    with patch.object(m, "check_ipv6_egress"):
        m.apply_egress_policy(policy)
    assert m.load_egress_policy() == policy
    assert "gspe1-ssl.ls.apple.com" in path.read_text()
    m.run(["systemctl", "stop", unit])
    m.start_check(protocol)
    assert m.is_active(unit)
    m.apply_egress_policy({"local": [], "sources": {}})
    assert "gspe1-ssl.ls.apple.com" not in path.read_text()
    print("PASS: existing HY2 service applied the egress policy and restarted with it")

def check_ad_scheduler(protocol, unit):
    policy = {"enabled": True, "record": True, "hours": 1, "updated": 0,
              "sources": {"https://example.org/ads": ["ads.example"]}}
    try:
        m.ensure_ads_timer()
        assert m.is_active(m.ADS_TIMER)
        assert m.run(["systemctl", "is-enabled", m.ADS_TIMER]).stdout.strip() == "enabled"
        m.apply_node_policy(m.ads_policy_path(), policy, "test", ads_policy=policy)
        assert "ads.example" in m.conf(protocol).read_text()
        assert "--serve-ad-records" in m.unitpath(protocol).read_text()
        with patch.object(m, "download_rule_text", return_value="another-ad.example"):
            m.refresh_ads_if_due()
        assert m.load_ads_policy()["updated"] > 0
        assert "another-ad.example" in m.conf(protocol).read_text()
        assert m.is_active(unit)
        policy = dict(m.load_ads_policy(), enabled=False)
        m.apply_node_policy(m.ads_policy_path(), policy, "test", ads_policy=policy)
        assert "another-ad.example" not in m.conf(protocol).read_text()
        assert "--serve-ad-records" not in m.unitpath(protocol).read_text()
        print("PASS: enabled the ad timer and applied a due subscription update to the running service")
    finally:
        m.remove_ads_timer()
        m.ads_policy_path().unlink(missing_ok=True)

if __name__ == "__main__":
    release = {}
    for line in Path("/etc/os-release").read_text().splitlines():
        key, separator, value = line.partition("=")
        if separator:
            release[key] = value.strip('"')
    version = release.get("VERSION_ID")
    if (os.geteuid() or release.get("ID") != "ubuntu" or
            os.environ.get("RKIT_DISPOSABLE_RUNNER") != f"ubuntu-{version}"):
        raise SystemExit("Run as root on an explicitly marked disposable Ubuntu VM only")
    m.root_required()
    m.ASSET_DIR = Path(sys.argv[1]).resolve()
    timezone_status = ["timedatectl", "show", "--property=Timezone", "--value"]
    original_zone = m.run(timezone_status).stdout.strip()
    try:
        with patch.object(m, "menu_choice", side_effect=["1", "0"]), patch.object(
            m, "confirm", return_value=True
        ):
            m.timezone_menu()
        assert m.run(timezone_status).stdout.strip() == "Asia/Shanghai"
        print("PASS: confirmed the system timezone was changed to Asia/Shanghai")
    finally:
        m.run(["timedatectl", "set-timezone", original_zone])
    for p in ("snell","hy2","reality"):
        if any(f.exists() for f in (m.cfgdir(p),m.unitpath(p),m.bindir(p))):
            raise SystemExit("test requires a clean machine")
        def collect(proto,version):
            info=dict(backend="sing-box",version=version,core_version=m.CORE_VERSION,
                      port={"snell":39171,"hy2":39172,"reality":39173}[proto],
                      password=secrets.token_urlsafe(24),listen="127.0.0.1",server="127.0.0.1",
                      sni="localhost",mode="default",clients=["127.0.0.1/32"])
            if proto=="reality":
                info.update(target="localhost",target_port=443)
            if proto=="hy2":
                for n in (39174,39175):m.free_port(n)
                info.update(hop=[39174,39175],hop_owned=True)
            return info
        unit=m.service(p)
        with patch.object(m,"export_nodes"),patch.object(m,"collect",side_effect=collect),patch.object(m,"confirm",return_value=True),patch.object(m,"prompt",side_effect=["2"] if p=="snell" else []):
            try:
                m.new_install(p)
                assert m.run(["systemctl","is-enabled",unit]).stdout.strip()=="enabled"
                pid=int(m.run(["systemctl","show",unit,"-p","MainPID","--value"]).stdout)
                uid=Path(f"/proc/{pid}").stat().st_uid
                assert uid!=0
                if p=="snell":
                    check_core_upgrade(p, unit)
                if p=="hy2":
                    check_egress_migration(p, unit)
                    check_ad_scheduler(p, unit)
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
    # Re-run the enabled boot oneshot on the disposable VM and verify its settings.
    if m.BBR_FILE.exists() or (m.UNIT/m.BBR_UNIT).exists():
        raise SystemExit("BBR test requires a clean machine")
    baseline=m.bbr_values()
    with patch.object(m,"confirm",return_value=True):
        try:
            m.set_bbr(False)
            assert m.run(["systemctl","is-enabled",m.BBR_UNIT]).stdout.strip()=="enabled"
            m.run(["systemctl","start",m.BBR_UNIT])
            assert m.bbr_values()==m.bbr_saved()[1]
            print("PASS: boot BBR settings were applied by the enabled systemd oneshot")
        finally:
            m.remove_bbr_boot()
            for key,value in ((m.TCP_CC,baseline[0]),(m.QDISC,baseline[1])):
                m.run(["sysctl","-w",f"{key}={value}"])
