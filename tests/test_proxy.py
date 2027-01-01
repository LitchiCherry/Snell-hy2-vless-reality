import hashlib
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
from types import SimpleNamespace
spec=importlib.util.spec_from_file_location("manager",Path(__file__).resolve().parents[1]/"proxy.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Regression(unittest.TestCase):
    def test_first_menu_installs_rkit(self):
        with tempfile.TemporaryDirectory() as d, ExitStack() as stack:
            target=Path(d)/"Rkit"
            stack.enter_context(patch.object(m,"SHORTCUT",target))
            stack.enter_context(patch.object(m,"open",return_value=stack.enter_context(tempfile.TemporaryFile())))
            for obj,key,val in [(m.sys,"argv",["proxy.py"]),(m.os,"umask",None),(m,"root_required",None),(m,"status",None)]:
                stack.enter_context(patch.object(obj,key) if val is None else patch.object(obj,key,val))
            stack.enter_context(patch.object(m,"prompt",side_effect=["bad","5","8","0","9","0","10","11","12","13","14","4"]))
            export=stack.enter_context(patch.object(m,"export_menu",return_value=True))
            uninstall = stack.enter_context(patch.object(m, "uninstall_rkit", return_value=False))
            diagnostics = [stack.enter_context(patch.object(m, name)) for name in
                           ("timezone_menu", "return_route_test", "ads_menu", "update_manager")]
            diagnostics[-1].return_value = False
            output = stack.enter_context(patch("builtins.print"))
            m.main()
            export.assert_called_once()
            uninstall.assert_called_once_with()
            for action in diagnostics:
                action.assert_called_once_with()
            menu = next(call.args[0] for call in output.call_args_list
                        if call.args and isinstance(call.args[0], str)
                        and call.args[0].startswith("1 Snell"))
            self.assertEqual(menu.splitlines()[0], "1 Snell")
            self.assertEqual(menu.splitlines()[-8:],
                             ["8 sing-box 核心管理", "9 IPv6 出口白名单", "10 时区设置",
                              "11 检测回程路由", "12 广告域名拦截", "13 更新本脚本", "14 卸载本脚本服务并删除所有节点", "0 退出"])
            self.assertEqual(target.read_bytes(),Path(m.__file__).read_bytes())
            self.assertEqual(target.stat().st_mode & 0o777,0o755)
            with patch.object(m,"copy") as copy:
                m.install_shortcut()
                copy.assert_not_called()

    def test_update_manager_checks_digest_and_atomically_replaces_shortcut(self):
        old = m.MANAGER_HEADER + f'VERSION = "{m.VERSION}"\n'.encode()
        new = m.MANAGER_HEADER + b'VERSION = "99.0.0"\n'
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            shortcut = Path(directory)/"Rkit"
            alias = shortcut.with_name("rkit")
            shortcut.write_bytes(old)
            if not alias.exists():
                alias.symlink_to("Rkit")
            stack.enter_context(patch.object(m, "SHORTCUT", shortcut))
            stack.enter_context(patch.object(m, "trusted_path"))
            stack.enter_context(patch.object(m, "need"))
            stack.enter_context(patch("builtins.print"))

            for valid in (False, True):
                def download(args):
                    file = args[args.index("-o") + 1]
                    sources = {
                        "release.json": ("https://api.github.com/repos/"+m.REPO+"/releases/latest",
                                         b'{"tag_name":"v99.0.0"}'),
                        "SHA256SUMS": ("/releases/download/v99.0.0/SHA256SUMS",
                                       f"{hashlib.sha256(new if valid else old).hexdigest()}  proxy.py\n".encode()),
                        "proxy.py": ("/releases/download/v99.0.0/proxy.py", new),
                    }
                    url, data = sources[file.name]
                    self.assertTrue(args[-1].endswith(url))
                    file.write_bytes(data)
                with patch.object(m, "run", side_effect=download):
                    if not valid:
                        with self.assertRaisesRegex(m.Failure, "SHA-256"):
                            m.update_manager()
                        self.assertEqual(shortcut.read_bytes(), old)
                    else:
                        self.assertTrue(m.update_manager())
                        self.assertEqual(alias.read_bytes(), new)
                        self.assertEqual(shortcut.stat().st_mode & 0o777, 0o755)
            self.assertTrue(m.install_shortcut())
            self.assertEqual(shortcut.read_bytes(), new)

    def test_update_selection_exits_old_menu_and_releases_lock(self):
        with ExitStack() as stack:
            lock = stack.enter_context(tempfile.TemporaryFile())
            for key, value in {"root_required": None, "install_shortcut": False,
                               "refresh_service_helpers": None, "status": None}.items():
                stack.enter_context(patch.object(m, key, return_value=value))
            stack.enter_context(patch.object(m.sys, "argv", ["Rkit"]))
            stack.enter_context(patch.object(m.os, "umask"))
            stack.enter_context(patch.object(m, "open", return_value=lock))
            stack.enter_context(patch.object(m, "menu_choice", return_value="13"))
            stack.enter_context(patch("builtins.print"))
            update = stack.enter_context(patch.object(m, "update_manager", return_value=True))
            self.assertTrue(m.main())
            self.assertTrue(lock.closed)
            update.assert_called_once_with()

    def test_existing_shortcut_gets_lowercase_alias(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,"SHORTCUT",Path(tmp)/"manager-command"):
            target=m.SHORTCUT
            target.write_bytes(Path(m.__file__).read_bytes())
            target.chmod(0o755)
            alias=target.with_name("rkit")
            with patch.object(m,"copy") as copy:
                m.install_shortcut()
                m.install_shortcut()
            self.assertTrue(alias.is_symlink())
            self.assertEqual(alias.resolve(),target.resolve())
            copy.assert_not_called()

    def test_install_keeps_unrelated_lowercase_shortcut(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(m,"SHORTCUT",Path(tmp)/"manager-command"):
            alias=m.SHORTCUT.with_name("rkit")
            alias.write_text("another program")
            m.install_shortcut()
            self.assertEqual(alias.read_text(),"another program")
            self.assertTrue(m.SHORTCUT.is_file())

    def test_status_labels_and_alignment(self):
        with patch.object(m,"owned",side_effect=lambda p:p=="hy2"), \
             patch.object(m,"old_owned",return_value=False), \
             patch.object(m,"read_meta",return_value={"port":443,"core_version":"1.2.3"}), \
             patch.object(m,"is_active",return_value=True), \
             patch.object(m,"ext",return_value=None), patch("builtins.print") as output:
            m.status()
        rendered=[call.args[0] for call in output.call_args_list]
        self.assertTrue(rendered[0].startswith("┌"))
        self.assertTrue(rendered[-1].startswith("└"))
        self.assertIn("Snell                  未安装",rendered[3])
        self.assertIn("Hysteria2              运行中（Rkit）  UDP 443",rendered[4])

    def test_snell_main_status_omits_version(self):
        with patch.object(m,"owned",side_effect=lambda p:p=="snell"), patch.object(
            m,"old_owned",return_value=False
        ), patch.object(m,"read_meta",return_value={"port":444,"version":"5"}), patch.object(
            m,"is_active",return_value=True
        ), patch.object(m,"ext",return_value=None), patch.object(m,"print_status_box") as box:
            m.status()
        rows=box.call_args.args[0]
        self.assertIn(("Snell                  运行中（Rkit）  TCP 444","运行中"),rows)
        self.assertEqual(len(rows),4)

    def test_snell_submenu_shows_protocol_version_and_compatibility(self):
        with patch.object(m, "protocol_status", return_value=("运行中（Rkit）  TCP 444", "运行中", None)), patch.object(
            m, "read_meta", return_value={"version": "5"}
        ), patch.object(m, "menu_choice", return_value="0"), patch("builtins.print") as output:
            m.menu_protocol("snell")
        output.assert_any_call("当前协议版本：V5")
        output.assert_any_call("Snell V5 兼容 V4 TCP，不支持 V5 QUIC。V6 请使用支持该版本的客户端。")

    def test_status_keeps_other_protocols_visible_when_metadata_is_corrupt(self):
        def owned(protocol):
            if protocol == "snell":
                raise ValueError("invalid JSON")
            return protocol == "hy2"
        with patch.object(m, "owned", side_effect=owned), patch.object(
            m, "old_owned", return_value=False
        ), patch.object(m, "read_meta", return_value={"port": 443}), patch.object(
            m, "is_active", return_value=True
        ), patch.object(m, "ext", return_value=None), patch.object(m, "print_status_box") as box:
            m.status()
        rows = box.call_args.args[0]
        self.assertIn(("Snell                  状态无法读取", None), rows)
        self.assertIn(("Hysteria2              运行中（Rkit）  UDP 443", "运行中"), rows)

    def test_hy2_status_shows_hopping_range_on_same_line(self):
        with patch.object(m, "owned", side_effect=lambda p: p == "hy2"), patch.object(
            m, "old_owned", return_value=False
        ), patch.object(m, "read_meta", return_value={"port": 443, "hop": [1443, 8443]}), patch.object(
            m, "is_active", return_value=True
        ), patch.object(m, "ext", return_value=None), patch.object(m, "print_status_box") as box:
            m.status()
        rows = box.call_args.args[0]
        self.assertIn(("Hysteria2              运行中（Rkit）  UDP 443 · 跳跃 1443–8443", "运行中"), rows)
        self.assertEqual(len(rows), 4)

    def test_status_box_colors_only_running_state(self):
        with patch.object(m.sys.stdout,"isatty",return_value=True), patch.dict(
            m.os.environ,{"TERM":"xterm"},clear=True
        ), patch("builtins.print") as output:
            m.print_status_box([("协议状态",None),("HY2 运行中 UDP 443","运行中"),("Snell 已停止","已停止")])
        colored=[c.args[0] for c in output.call_args_list if "\033" in c.args[0]]
        self.assertEqual(len(colored),1)
        self.assertIn("HY2 \033[32m运行中\033[0m UDP 443",colored[0])

    def test_confirmation_default_yes(self):
        for answer, expected in (("", True), ("y", True), ("n", False)):
            with patch.object(m,"prompt",return_value=answer) as prompt:
                self.assertEqual(m.confirm("继续？"),expected)
                prompt.assert_called_once_with("继续？ [y/n]")

    def test_timezone_menu_checks_the_effective_timezone(self):
        get = ["timedatectl", "show", "--property=Timezone", "--value"]
        clock = ["env", "-u", "TZ", "date", "+%Y-%m-%d %H:%M:%S %Z (%z)"]
        with patch.object(m, "menu_choice", side_effect=["1", "1", "0"]), patch.object(
            m, "confirm", return_value=True
        ) as confirm, patch(
            "builtins.print"
        ) as output, patch.object(m, "run", side_effect=[
            SimpleNamespace(stdout="UTC"), SimpleNamespace(stdout="2027-01-01 00:00:00 UTC (+0000)"),
            None, SimpleNamespace(stdout="Asia/Shanghai"),
            SimpleNamespace(stdout="2027-01-01 08:00:00 CST (+0800)"),
            SimpleNamespace(stdout="2027-01-01 08:00:01 CST (+0800)"),
        ]) as run:
            m.timezone_menu()
        self.assertEqual([args.args[0] for args in run.call_args_list],
                         [get, clock, ["timedatectl", "set-timezone", "Asia/Shanghai"], get, clock, clock])
        confirm.assert_called_once()
        output.assert_any_call("当前本地时间：2027-01-01 08:00:00 CST (+0800)")
        output.assert_any_call("设置成功，时区已生效（Asia/Shanghai）。")
        output.assert_any_call("当前已是北京时间（Asia/Shanghai）。")

    def test_return_route_uses_only_local_traceroute(self):
        with patch.object(m.shutil, "which", return_value="/usr/bin/traceroute"), patch(
            "builtins.print"
        ), patch.object(m, "run", return_value=SimpleNamespace(returncode=0)) as run:
            m.return_route_test()
        self.assertEqual(run.call_count, 8)
        for invocation in run.call_args_list:
            command = invocation.args[0]
            self.assertEqual(command[:3], ["traceroute", "-4", "-n"])
            self.assertTrue(m.ipaddress.IPv4Address(command[-1]).is_global)

    def test_core_cleanup_requires_two_explicit_confirmations(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            for key in ("ROOT", "BIN", "UNIT", "CACHE"):
                stack.enter_context(patch.object(m, key, root/key))
            stack.enter_context(patch.object(m, "trusted_path"))
            stack.enter_context(patch("builtins.print"))
            m.write(m.meta("hy2"), m.jd({"core_version": m.CORE_VERSION}))
            old = m.CACHE/m.PREVIOUS_CORE["assets"][0]["name"]
            current = m.CACHE/m.LOCK["assets"][0]["name"]
            unrelated = m.CACHE/"sing-box-manual-backup.tar.gz"
            for file in (old, current, unrelated):
                m.write(file, "fixture")
            for answers in ([""], ["n"], ["y", ""], ["y", "n"]):
                with patch.object(m, "prompt", side_effect=answers):
                    m.clean_old_cores()
                self.assertTrue(old.is_file())
            with patch.object(m, "prompt", side_effect=["y", "y"]) as prompt:
                m.clean_old_cores()
            self.assertEqual(prompt.call_count, 2)
            self.assertFalse(old.exists())
            self.assertTrue(current.is_file())
            self.assertTrue(unrelated.is_file())

    def test_core_cleanup_refuses_when_a_node_still_uses_old_core(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            for key in ("ROOT", "BIN", "UNIT", "CACHE"):
                stack.enter_context(patch.object(m, key, root/key))
            stack.enter_context(patch.object(m, "trusted_path"))
            old = m.PREVIOUS_CORE["core_version"]
            m.write(m.meta("hy2"), m.jd({"core_version": old}))
            with patch.object(m, "prompt") as prompt, self.assertRaisesRegex(m.Failure, "Hysteria2"):
                m.clean_old_cores()
            prompt.assert_not_called()

    def test_rkit_collision(self):
        with tempfile.TemporaryDirectory() as d, patch.object(m,"SHORTCUT",Path(d)/"Rkit"):
            m.SHORTCUT.write_text("other")
            with self.assertRaises(m.Failure):m.install_shortcut()
            self.assertEqual(m.SHORTCUT.read_text(),"other")
            m.SHORTCUT.unlink()
            m.SHORTCUT.symlink_to("missing")
            with self.assertRaises(m.Failure):m.install_shortcut()
            self.assertTrue(m.SHORTCUT.is_symlink())

    def test_lock_matches(self):
        d=json.loads((Path(__file__).resolve().parents[1]/"assets.lock.json").read_text())
        self.assertEqual(d,m.LOCK)
        self.assertEqual(4,len(d["assets"]))
        for a in d["assets"]:
            self.assertRegex(a["sha256"],r"^[0-9a-f]{64}$")
            self.assertTrue(a["mirror"])
            self.assertEqual(a["protocol"],"sing-box")
    def test_download_assets_pinned_to_this_repository(self):
        prefix=f"https://github.com/{m.REPO}/releases/download/{m.LOCK['mirror_tag']}/"
        assets=m.LOCK["assets"]+m.LOCK["sources"]
        for asset in assets:
            self.assertEqual(asset["url"],prefix+asset["name"])
            self.assertRegex(asset["sha256"],r"^[0-9a-f]{64}$")
        archives=[entry for entry in assets if entry.get("kind")=="offline-build"]
        self.assertEqual(len(archives),1)

    def test_arch(self):
        self.assertEqual(m.CORE_VERSION,m.asset(arch="amd64")["version"])
        with self.assertRaises(m.Failure):m.asset(arch="unsupported")
    def test_config_separation(self):
        self.assertEqual(3,len({m.conf(p) for p in m.PROTO}))
        self.assertEqual(3,len({m.service(p) for p in m.PROTO}))
        self.assertEqual(3,len({m.binary(p) for p in m.PROTO}))
        for p in m.PROTO:
            unit=m.service_text(p)
            self.assertIn(str(m.binary(p))+" run -c %d/config.json",unit)
            self.assertIn("LoadCredential=config.json:"+str(m.conf(p)),unit)
            self.assertIn("DynamicUser=yes",unit)
            self.assertIn("User=rkit-"+p,unit)
            self.assertNotIn("User=root",unit)
            self.assertIn("--network-down "+p,unit)
            for other in set(m.PROTO)-{p}:
                self.assertNotIn(str(m.binary(other)),unit)
                self.assertNotIn(str(m.conf(other)),unit)
                self.assertNotIn(m.service(other),unit)
        self.assertIn("service-helper.py",m.service_text("hy2"))
        self.assertNotIn("hop-helper.py",m.service_text("snell"))
    def test_port(self):
        for x in [0,65536,"x","22.5"]:
            with self.assertRaises(m.Failure):m.validate_port(x)
        self.assertEqual(443,m.validate_port("443"))
        with patch.object(m,"listening",return_value={("udp",12345)}),patch.object(m,"ext",return_value=None),patch.object(m,"ownership",return_value=False):
            with self.assertRaises(m.Failure):m.free_port(12345)
            m.free_port(12346)
    def test_port_stopped(self):
        with patch.object(m,"listening",return_value=set()),patch.object(m,"ext",return_value=None),patch.object(m,"ownership",return_value=False),patch.object(m,"configured_port",side_effect=lambda p:12345 if p=="snell" else None):
            with self.assertRaises(m.Failure):m.free_port(12345)
    def test_bad_menu_and_port_input_retry_without_leaving_the_screen(self):
        with patch.object(m,"prompt",side_effect=["","oops","8","2"]), patch("builtins.print"):
            self.assertEqual(m.menu_choice("012"),"2")
        def free_port(port, exclude=None):
            if port==443:
                raise m.PortConflict("端口已占用")
        with patch.object(m,"prompt",side_effect=["1e3","443","65536","444"]), patch.object(m,"free_port",side_effect=free_port):
            self.assertEqual(m.choose_port(443),444)

    def test_port_inspection_failure_is_not_reported_as_bad_input(self):
        with patch.object(m,"prompt",return_value="444") as prompt, patch.object(
            m,"free_port",side_effect=m.Failure("无法查询监听端口")
        ):
            with self.assertRaisesRegex(m.Failure,"无法查询监听端口"):
                m.choose_port(443)
        prompt.assert_called_once()

    def test_invalid_snell_psk_retries_and_can_cancel(self):
        with patch("getpass.getpass",side_effect=["too-short","invalid password","0"]) as getpass:
            with self.assertRaises(m.Cancelled):
                m.secret_input("认证密码",m.snell_psk)
        self.assertEqual(getpass.call_count,3)

    def test_reality_target_retry_keeps_unrelated_install_settings(self):
        with patch.object(m,"prompt",side_effect=["https://bad.example","first.example","bad","443","second.example","8443"]), patch.object(
            m,"test_target",side_effect=[m.Failure("目标验证失败"),None]
        ) as probe:
            self.assertEqual(m.reality_target(),("second.example",8443))
        self.assertEqual([c.args for c in probe.call_args_list],[("first.example",443),("second.example",8443)])

    def test_install_cancel_does_not_download_core_or_write_config(self):
        with ExitStack() as stack:
            for key in ("owned","old_owned","ext"):
                stack.enter_context(patch.object(m,key,return_value=False))
            with tempfile.TemporaryDirectory() as tmp:
                for key in ("ROOT","BIN","UNIT"):
                    stack.enter_context(patch.object(m,key,Path(tmp)/key))
                stack.enter_context(patch.object(m,"version_select",return_value="5"))
                stack.enter_context(patch.object(m,"collect",return_value={"server":"8.8.8.8","port":444,"version":"5","clients":[]}))
                stack.enter_context(patch.object(m,"confirm",return_value=False))
                stage=stack.enter_context(patch.object(m,"stage_binary"))
                self.assertFalse(m.new_install("snell"))
                stage.assert_not_called()
                self.assertFalse(m.cfgdir("snell").exists())

    def test_return_from_hopping_menu_keeps_saved_range(self):
        with patch.object(m,"owned",return_value=True), patch.object(m,"require_upgrade"), patch.object(
            m,"read_meta",return_value={"port":443,"hop":[1443,8443]}
        ), patch.object(m,"prompt",return_value="0"), patch.object(m,"write") as write:
            self.assertFalse(m.set_hopping())
        write.assert_not_called()

    def test_snell_generated_psk_matches_reference_format(self):
        with patch("getpass.getpass",return_value=""):
            psk=m.secret_input("认证密码",m.snell_psk)
        self.assertRegex(psk,r"^[A-Za-z0-9]{20}$")

    def test_snell(self):
        d=dict(port=12345,password="abcdefghijklmnopqrstuvwxyz",version="6",mode="unshaped")
        c=m.snell_config(d)["inbounds"][0]
        self.assertEqual("unshaped",c["mode"])
        d["version"]="5";c=m.snell_config(d)["inbounds"][0]
        self.assertNotIn("mode",c);self.assertEqual(5,c["version"])
    def test_endpoint(self):
        self.assertEqual("[::1]:443",m.endpoint("::1",443));self.assertEqual("127.0.0.1:443",m.endpoint("127.0.0.1",443))
        self.assertEqual("www.debian.org",m.host("www.debian.org"))
        with self.assertRaises(m.Failure):m.host("evil;curl")
    def test_hop_rules(self):
        x=m.hopping_rules({"hop":[12346,12349],"port":12345})
        self.assertIn("table inet shv_hy2",x);self.assertIn("udp dport 12346-12349 redirect to :12345",x)
        self.assertNotIn("flush",x)
    def test_asset_hash_fail_closed(self):
        with tempfile.TemporaryDirectory() as tmp:
            cache=Path(tmp); a=m.asset(arch="amd64")
            (cache/a["name"]).write_bytes(b"wrong")
            with patch.object(m,"CACHE",cache),patch.object(m,"ASSET_DIR",None):
                with self.assertRaises(m.Failure):m.obtain(a)
    def test_private_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"secret";m.write(f,"private")
            self.assertEqual(0o600, f.stat().st_mode & 0o777)
            self.assertEqual("private",f.read_text())
    def test_external_install_never_touches_config(self):
        with patch.object(m,"owned",return_value=False),patch.object(m,"old_owned",return_value=False),patch.object(m,"ext",return_value=("snell.service",Path("/etc/snell/snell-server.conf"),Path("/usr/local/bin/snell-server"))),patch.object(m,"stage_binary") as install:
            with self.assertRaises(m.Failure):m.new_install("snell")
            install.assert_not_called()
    def test_reality_config(self):
        d=m.reality_config({"port":12345,"uuid":"a","shortid":"12","target":"www.debian.org","target_port":443,"sni":"www.debian.org","private":"b"})
        c=d["inbounds"][0]
        self.assertEqual("xtls-rprx-vision",c["users"][0]["flow"])
        self.assertEqual("www.debian.org",c["tls"]["reality"]["handshake"]["server"])
    def test_hy2_config(self):
        c=m.hy2_config({"port":12345,"password":"test","obfs":"obfs"},Path("/tmp/cert"))["inbounds"][0]
        self.assertEqual("hysteria2",c["type"]);self.assertEqual("test",c["users"][0]["password"])
        self.assertEqual("obfs",c["obfs"]["password"])
        self.assertEqual("/tmp/cert/cert.pem",c["tls"]["certificate_path"])
    def test_client_exports(self):
        base={"server":"2001:db8::1","port":12345,"password":"test,password123","version":"5","mode":"unshaped"}
        v5=m.mihomo_node("snell",base)
        self.assertEqual(v5["version"],5);self.assertNotIn("mode",v5)
        line=m.loon_node("snell",base)
        self.assertIn('OpenSnell,[2001:db8::1],12345,psk="test,password123",version=5',line)
        v6=dict(base,version="6")
        self.assertEqual("unshaped",m.mihomo_node("snell",v6)["mode"])
        with self.assertRaises(m.Failure):m.loon_node("snell",v6)
        hy2=dict(base,sni="example.com",obfs="obfs,password",hop=[20000,20100],bandwidth={"up":5,"down":10})
        with patch.object(m,"certificate_pin",return_value="a"*64):
            hy=m.mihomo_node("hy2",hy2)
            self.assertFalse(hy["skip-cert-verify"]);self.assertEqual(hy["fingerprint"],"a"*64)
            self.assertEqual(hy["ports"],"20000-20100")
            self.assertNotIn("up",hy)
            self.assertNotIn("down",hy)
            line=m.loon_node("hy2",hy2)
            self.assertNotIn("download-bandwidth",line)
            self.assertIn('server-ports="20000:20100"',line);self.assertIn("tls-cert-sha256="+"a"*64,line)
            self.assertIn('salamander-password="obfs,password"',line)
        real=dict(base,uuid="123e4567-e89b-12d3-a456-426614174000",sni="example.com",public="a"*43,private="never-export-this-private-key",shortid="0123456789abcdef")
        r=m.mihomo_node("reality",real);line=m.loon_node("reality",real)
        text=m.mihomo_yaml([v5,hy,r])
        self.assertTrue(text.startswith("proxies:\n  - name:"))
        self.assertIn('      short-id: "0123456789abcdef"',text)
        self.assertIn('public-key="'+"a"*43+'"',line);self.assertNotIn(real["private"],text+line)
        self.assertIn("transport=tcp,flow=xtls-rprx-vision",line)
        with self.assertRaises(m.Failure):m.loon_quote('unsupported"quote')
    def test_collect_hy2_hopping_for_install_and_export(self):
        with patch.object(m,"choose_port",return_value=443), patch.object(
            m,"server_address",return_value="8.8.8.8"
        ), patch.object(m,"secret_input",return_value="test-password"), patch.object(
            m,"confirm",return_value=False
        ), patch.object(m,"prompt",side_effect=["","38400","38405"]), patch.object(m,"need"), patch.object(
            m,"listening",return_value=set()
        ), patch.object(m,"check_port_range") as free, patch.object(
            m,"run",return_value=SimpleNamespace(returncode=1)
        ), patch.object(m,"certificate_pin",return_value="a"*64):
            node=m.collect("hy2","2")
            self.assertEqual(node["hop"],[38400,38405])
            self.assertIn("udp dport 38400-38405 redirect to :443",m.hopping_rules(node))
            self.assertEqual(m.mihomo_node("hy2",node)["ports"],"38400-38405")
            self.assertIn('server-ports="38400:38405"',m.loon_node("hy2",node))
            free.assert_called_once_with(38400,38405,ignore_hop=True,used_ports=set())

    def test_hy2_invalid_range_retries_and_keeps_install_inputs(self):
        with patch.object(m,"choose_port",return_value=443) as port, patch.object(
            m,"server_address",return_value="8.8.8.8"
        ) as server, patch.object(m,"secret_input",return_value="test-password") as password, patch.object(
            m,"confirm",return_value=False
        ), patch.object(m,"prompt",side_effect=["","wrong","8443","1443","400","450","1443","8443"]), patch.object(
            m,"need"
        ), patch.object(m,"listening",return_value=set()), patch.object(m,"check_port_range"), patch.object(
            m,"run",return_value=SimpleNamespace(returncode=1)
        ):
            node=m.collect("hy2","2")
        self.assertEqual(node["hop"],[1443,8443])
        self.assertIn("udp dport 1443-8443 redirect to :443",m.hopping_rules(node))
        port.assert_called_once()
        server.assert_called_once()
        password.assert_called_once()

    def test_large_hy2_range_checks_node_configs_once(self):
        with patch.object(m,"listening",return_value=set()) as listen, patch.object(
            m,"configured_port",side_effect=lambda p:38405 if p=="reality" else None
        ) as configured, patch.object(m,"ext",return_value=None):
            with self.assertRaisesRegex(m.Failure,"38405"):
                m.check_port_range(1443,45000,ignore_hop=True)
        listen.assert_called_once()
        self.assertEqual(configured.call_count,len(m.PROTO))

    def test_save_hopping_and_export(self):
        with tempfile.TemporaryDirectory() as tmp, ExitStack() as stack:
            stack.enter_context(patch.object(m,"ROOT",Path(tmp)))
            m.write(m.meta("hy2"),m.jd({"port":12345}))
            for name,value in {"owned":True,"require_upgrade":None,"need":None,
                               "listening":set(),"check_port_range":None,
                               "save_snapshot":None,"is_active":True,"start_check":None,
                               "run":SimpleNamespace(returncode=1)}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            stack.enter_context(patch.object(m,"prompt",side_effect=["1","20000","20100"]))
            confirm=stack.enter_context(patch.object(m,"confirm",return_value=True))
            m.set_hopping()
            self.assertEqual(m.read_meta("hy2")["hop"],[20000,20100])
            confirm.assert_not_called()

    def test_view_configuration_outputs_both_formats_without_confirmation(self):
        rec={"version":"5","port":12345,"password":"abcdefghijklmnop","server":"127.0.0.1"}
        with patch.object(m,"prompt",return_value="1") as prompt, patch.object(
            m,"owned",return_value=True
        ), patch.object(m,"read_meta",return_value=rec), patch.object(m,"confirm") as confirm, patch(
            "builtins.print"
        ) as output:
            self.assertTrue(m.export_menu())
        prompt.assert_called_once()
        confirm.assert_not_called()
        self.assertIn("=== Mihomo ===",str(output.call_args_list))
        self.assertIn("=== Loon ===",str(output.call_args_list))

    def test_hy2_menu_exposes_hopping_option(self):
        with patch.object(m,"prompt",side_effect=["8","0"]), patch.object(m,"set_hopping") as hopping, patch("builtins.print") as output:
            m.menu_protocol("hy2")
        output.assert_any_call("8 设置 UDP 跳跃端口")
        hopping.assert_called_once_with()

    def test_export_only_lists_available_protocols(self):
        record = {"port": 443}
        with patch.object(m, "owned", side_effect=lambda p: p == "hy2"), patch.object(
            m, "read_meta", return_value=record
        ), patch.object(m, "menu_choice", return_value="1") as selection, patch.object(
            m, "export_nodes"
        ) as export, patch("builtins.print") as output:
            self.assertTrue(m.export_menu())
        output.assert_any_call("1 Hysteria2")
        self.assertEqual(list(selection.call_args.args[0]), [0, 1])
        export.assert_called_once_with([("hy2", record)])

    def test_blank_whitelist_input_does_not_apply_policy(self):
        with patch.object(m, "load_egress_policy", return_value={"local": [], "sources": {}}), patch.object(
            m, "menu_choice", side_effect=["2", "0"]
        ), patch.object(m, "prompt", return_value=""), patch.object(
            m, "apply_egress_policy"
        ) as apply, patch("builtins.print") as output:
            m.ipv6_egress_menu()
        apply.assert_not_called()
        output.assert_any_call("未完成：未输入有效规则。")

    def test_ads_subscription_formats_and_default_off(self):
        entries = m.parse_ad_subscription("! Title\n0.0.0.0 ads.example\n"
                                          "payload:\n - '+.tracking.example'\nads.example")
        self.assertEqual(entries, ["+.tracking.example", "ads.example"])
        config = {"route": {"rules": [{"action": "resolve"}]}}
        self.assertEqual(m.apply_ad_rules(config, {"enabled": False, "sources": {"test": entries}}),
                         {"route": {"rules": [{"action": "resolve"}]}})
        with self.assertRaises(m.Failure):
            m.parse_ad_subscription("https://example.org/ad.js")

    def test_ad_records_group_by_domain_and_protocol(self):
        def entry(domain, stamp):
            return m.jd({"MESSAGE": m.AD_RECORD_PREFIX + json.dumps([domain, "supplied"]),
                         "__REALTIME_TIMESTAMP": str(stamp)})
        def journal(args, **kwargs):
            unit = args[args.index("-u") + 1]
            chunks = {
                m.service("hy2"): [entry("ads.example", 1000000), entry("ads.example", 3000000)],
                m.service("snell"): [entry("ads.example", 2000000)],
                m.service("reality"): [],
            }
            return SimpleNamespace(returncode=0, stdout="\n".join(chunk.strip().replace("\n", "") for chunk in chunks[unit]))
        with patch.object(m, "run", side_effect=journal), patch("builtins.print") as output:
            m.show_ad_records({"record": True, "enabled": True})
        rows = [call.args[0] for call in output.call_args_list if call.args[0].startswith("ads.example")]
        self.assertEqual(len(rows), 2)
        self.assertRegex(rows[0], r"ads.example\s+Hysteria2\s+2\b")
        self.assertRegex(rows[1], r"ads.example\s+Snell\s+1\b")

    def test_ad_log_ignores_other_reject_actions(self):
        pending = {}
        self.assertIsNone(m.consume_ad_log(
            "INFO[0000] [12 1ms] inbound/hysteria2[hy2-in]: inbound connection to ads.example:443", pending))
        self.assertIsNone(m.consume_ad_log(
            "DEBUG[0000] [12 2ms] router: match[0] ip_is_private=true => reject", pending))
        self.assertEqual(m.consume_ad_log(
            "DEBUG[0000] [12 2ms] router: match[4] rule_set=rkit-ad-block => reject", pending),
            ("ads.example", "supplied"))

    def test_ad_records_page_at_50_and_zero_returns_without_more_rows(self):
        rows = [((f"ads{i}.example", "hy2"), (1, 1000000, "supplied")) for i in range(101)]
        with patch.object(m.sys.stdin, "isatty", return_value=True), patch.object(
            m.sys.stdout, "isatty", return_value=True
        ), patch.object(m, "menu_choice", side_effect=["", "0"]) as choice, patch("builtins.print") as output:
            m.display_ad_record_pages(rows, False)
        printed = [call.args[0] for call in output.call_args_list if call.args]
        self.assertEqual(sum(str(line).startswith("ads") for line in printed), 100)
        self.assertIn("最近 1 小时 · 第 1/3 页 · 共 101 条", printed)
        self.assertIn("最近 1 小时 · 第 2/3 页 · 共 101 条", printed)
        self.assertNotIn("最近 1 小时 · 第 3/3 页 · 共 101 条", printed)
        self.assertEqual(choice.call_count, 2)

    def test_ads_timer_does_not_download_when_disabled_or_not_due(self):
        for state in (False, True):
            with patch.object(m, "load_ads_policy", return_value={
                "enabled": state, "hours": 24, "updated": 2000
            }), patch.object(m.time, "time", return_value=3000), patch.object(m, "refresh_ads_policy") as refresh:
                m.refresh_ads_if_due()
                refresh.assert_not_called()

    def test_ads_settings_skip_restarting_an_enabled_active_timer(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(
            m, "UNIT", Path(directory)
        ), patch.object(m, "check_ads_units"), patch.object(
            m, "is_active", return_value=True
        ), patch.object(m, "run", return_value=SimpleNamespace(stdout="enabled\n")) as run:
            for name, content in m.ads_units().items():
                (m.UNIT / name).write_text(content)
            m.ensure_ads_timer()
        run.assert_called_once_with(["systemctl", "show", "-p", "UnitFileState", "--value", m.ADS_TIMER])

    def test_view_none_returns_to_parent(self):
        with patch.object(m,"prompt",return_value="2"), patch.object(m,"owned",return_value=False), patch(
            "builtins.print"
        ) as output:
            self.assertFalse(m.export_menu())
        output.assert_any_call("没有可查看的 Rkit 节点配置。")

    def test_view_from_protocol_signals_main_to_exit(self):
        with patch.object(m,"prompt",return_value="2") as prompt, patch.object(m,"export_menu",return_value=True) as view:
            self.assertTrue(m.menu_protocol("hy2"))
        prompt.assert_called_once()
        view.assert_called_once_with("hy2")

    def test_autostart_only_accepts_persistent_enable(self):
        with patch.object(m,"run",side_effect=[SimpleNamespace(stdout=""),SimpleNamespace(stdout="enabled-runtime")]):
            with self.assertRaisesRegex(m.Failure,"未能确认"):
                m.set_boot_start("shv-hy2.service",True)

    def test_delete_does_not_stop_if_autostart_cannot_be_disabled(self):
        with ExitStack() as stack:
            for name,value in {"owned":True,"require_upgrade":None,"confirm":True,
                               "save_snapshot":Path("/backup")}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            stack.enter_context(patch.object(m,"set_boot_start",side_effect=m.Failure("仍为 enabled")))
            run=stack.enter_context(patch.object(m,"run"))
            with self.assertRaisesRegex(m.Failure,"取消开机启动未完成"):
                m.uninstall("hy2")
            run.assert_not_called()

    def test_uninstall_refuses_to_remove_running_node(self):
        with ExitStack() as stack:
            for name,value in {"owned":True,"require_upgrade":None,"confirm":True,
                               "save_snapshot":Path("/backup"),"is_active":True,
                               "run":SimpleNamespace(returncode=0),"set_boot_start":None,"start_check":None}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            remove=stack.enter_context(patch.object(m.shutil,"rmtree"))
            with self.assertRaisesRegex(m.Failure,"删除未完成"):
                m.uninstall("hy2")
            remove.assert_not_called()

    def test_uninstall_keeps_stopped_node_on_firewall_failure(self):
        with ExitStack() as stack:
            for name,value in {"owned":True,"require_upgrade":None,"confirm":True,
                               "save_snapshot":Path("/backup"),"is_active":False,
                               "run":SimpleNamespace(returncode=1),"set_boot_start":None}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            hook=stack.enter_context(patch.object(m,"network_hook",side_effect=m.Failure("规则已变更")))
            restart=stack.enter_context(patch.object(m,"start_check"))
            remove=stack.enter_context(patch.object(m.shutil,"rmtree"))
            with self.assertRaisesRegex(m.Failure,"服务已停止，删除未完成"):
                m.uninstall("hy2")
            hook.assert_called_once_with("hy2",False)
            restart.assert_not_called()
            remove.assert_not_called()

    def test_remove_rkit_requires_explicit_second_confirmation(self):
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            shortcut=Path(t)/"manager-command"
            alias=shortcut.with_name("rkit")
            alias.symlink_to(shortcut.name)
            shortcut.write_text("#!/usr/bin/env python3\n# SHV-PROXY MANAGER\n")
            stack.enter_context(patch.object(m,"SHORTCUT",shortcut))
            stack.enter_context(patch.object(m,"trusted_path"))
            stack.enter_context(patch.object(m,"owned",return_value=True))
            stack.enter_context(patch.object(m,"require_upgrade"))
            stack.enter_context(patch.object(m,"confirm",return_value=True))
            deletion=stack.enter_context(patch.object(m,"delete_node"))
            stack.enter_context(patch.object(m,"remove_bbr_boot"))
            with patch.object(m,"prompt",side_effect=["","n"]):
                self.assertFalse(m.uninstall_rkit())
            deletion.assert_not_called()
            self.assertTrue(shortcut.exists())
            with patch.object(m,"prompt",return_value="y"):
                self.assertTrue(m.uninstall_rkit())
            self.assertEqual([c.args for c in deletion.call_args_list],[(p,) for p in m.PROTO])
            self.assertFalse(shortcut.exists())
            self.assertFalse(alias.is_symlink())

    def test_remove_rkit_keeps_shortcut_after_partial_failure(self):
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            shortcut=Path(t)/"Rkit"
            shortcut.touch()
            for key,value in dict(SHORTCUT=shortcut,owned=True,require_upgrade=None,confirm=True,menu_choice="y").items():
                if key=="SHORTCUT":
                    stack.enter_context(patch.object(m,key,value))
                else:
                    stack.enter_context(patch.object(m,key,return_value=value))
            stack.enter_context(patch.object(m,"check_rkit_shortcut",return_value=True))
            deletion=stack.enter_context(patch.object(m,"delete_node",side_effect=[None,m.Failure("不能停服")]))
            with self.assertRaisesRegex(m.Failure,"Rkit 命令已保留"):
                m.uninstall_rkit()
            self.assertEqual([c.args for c in deletion.call_args_list],[("snell",),("hy2",)])
            self.assertTrue(shortcut.exists())

    def test_global_upgrade_checks_every_node_before_modifying_any(self):
        old = m.PREVIOUS_CORE["core_version"]
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            for key in ("ROOT", "BIN", "UNIT"):
                stack.enter_context(patch.object(m, key, Path(t)/key))
            for p in m.PROTO:
                m.write(m.meta(p), m.jd({"backend": "sing-box", "core_version": old}))
                m.write(m.conf(p), "{}")
                m.write(m.unitpath(p), m.service_text(p))
                m.write(m.binary(p), b"old", 0o755)
            stack.enter_context(patch.object(m, "trusted_path"))
            stack.enter_context(patch.object(m, "config_text", return_value="{}"))
            stack.enter_context(patch.object(m, "is_active", return_value=True))
            stack.enter_context(patch.object(
                m, "stage_binary", side_effect=lambda p, v, d: m.write(d, b"old" if v == old else b"new")
            ))
            confirm = stack.enter_context(patch.object(m, "confirm"))
            output = stack.enter_context(patch("builtins.print"))
            def validate(args, **kwargs):
                incompatible = args[-1] == m.conf("hy2")
                return SimpleNamespace(returncode=int(incompatible), stderr='unknown field "legacy_field"' if incompatible else "")
            stack.enter_context(patch.object(m, "run", side_effect=validate))
            m.update_core()
            confirm.assert_not_called()
            self.assertTrue(all(m.binary(p).read_bytes() == b"old" for p in m.PROTO))
            self.assertTrue(all(m.read_meta(p)["core_version"] == old for p in m.PROTO))
            messages = str(output.call_args_list)
            self.assertIn("Hysteria2", messages)
            self.assertIn("legacy_field", messages)
            self.assertIn("VLESS REALITY (Vision)：配置通过", messages)

    def test_lifecycle_isolation(self):
        # Exercise manager mutation paths without host systemd or firewall.
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            dest=Path(t)
            for key in ("ROOT","BIN","UNIT","BACKUP","CACHE","SHORTCUT"):
                stack.enter_context(patch.object(m,key,dest/key))
            for key, val in {"trusted_path":None,"ext":None,"listening":set(),"confirm":True,"is_active":True,"verify_config":None,"install_shortcut":None,"start_check":None,"apply_hop":None,"need":None}.items():
                stack.enter_context(patch.object(m,key,return_value=val))
            export=stack.enter_context(patch.object(m,"export_nodes"))
            boot_state={}
            def system_command(args, **kwargs):
                if args[:2]==["systemctl","enable"]:
                    boot_state[args[-1]]="enabled"
                elif args[:2]==["systemctl","disable"]:
                    boot_state[args[-1]]="disabled"
                return SimpleNamespace(returncode=0,stdout=boot_state.get(args[-1],"") if args[1:3]==["show","-p"] else "")
            run=stack.enter_context(patch.object(m,"run",side_effect=system_command))
            def fake_stage(p,v,d):m.write(d,b"same-core",0o755)
            stack.enter_context(patch.object(m,"stage_binary",side_effect=fake_stage))
            def collect(p,v):
                return dict(clients=[],version=v,core_version=m.CORE_VERSION,backend="sing-box",server="127.0.0.1",port=20001+list(m.PROTO).index(p),password="abcdefghijklmnop",mode="default",sni="localhost",uuid="123e4567-e89b-12d3-a456-426614174000",target="localhost",target_port=443,private="test",public="test",shortid="12")
            stack.enter_context(patch.object(m,"collect",side_effect=collect))
            stack.enter_context(patch.object(m,"reality_key",return_value=("test-private","test-public")))
            stack.enter_context(patch.object(m,"version_select",side_effect=lambda p:{"snell":"6","hy2":"2","reality":"vision"}[p]))
            stack.enter_context(patch.object(m,"make_cert",side_effect=lambda d,s:(m.write(d/"cert.pem","cert"),m.write(d/"key.pem","key"))))
            def state(p):return {str(f):f.read_bytes() for f in [*m.cfgdir(p).rglob("*"),*m.bindir(p).rglob("*"),m.unitpath(p)] if f.is_file()}
            for p in m.PROTO:
                before={q:state(q) for q in m.PROTO if q!=p};m.new_install(p)
                self.assertEqual(before,{q:state(q) for q in before})
                export.assert_called_with([(p,m.read_meta(p))])
            for p in m.PROTO:
                other={q:state(q) for q in m.PROTO if q!=p}
                run.reset_mock()
                with patch.object(m,"prompt",side_effect=["1","30001"]):m.modify(p)
                self.assertEqual(other,{q:state(q) for q in other})
                with patch.object(m,"is_active",side_effect=[False,False]):
                    m.uninstall(p)
                commands=[c.args[0] for c in run.call_args_list]
                self.assertLess(commands.index(["systemctl","disable",m.service(p)]),
                                len(commands)-1-commands[::-1].index(["systemctl","stop",m.service(p)]))
                self.assertEqual(boot_state[m.service(p)],"disabled")
                self.assertFalse(m.cfgdir(p).exists());self.assertFalse(m.bindir(p).exists())
                self.assertEqual(other,{q:state(q) for q in other})
                for c in run.call_args_list:
                    args=c.args[0]
                    for q in other:self.assertNotIn(m.service(q),args)
                m.new_install(p)
                self.assertEqual(other,{q:state(q) for q in other})
    def test_integrity_and_restore(self):
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            for key in ("ROOT","BIN","UNIT","BACKUP"):
                stack.enter_context(patch.object(m,key,Path(t)/key))
            stack.enter_context(patch.object(m,"trusted_path"))
            stack.enter_context(patch.object(m,"run"))
            stack.enter_context(patch.object(m,"verify_config"))
            stack.enter_context(patch.object(m,"start_check"))
            stack.enter_context(patch.object(m,"stage_binary",side_effect=lambda p,v,f:m.write(f,"verified")))
            p="snell"
            m.write(m.meta(p),m.jd(dict(backend="sing-box",version="6",port=10001,password="example-password",clients=[])))
            m.write(m.unitpath(p),"old")
            m.write(m.binary(p),"old")
            d=m.save_snapshot(p)
            m.write(d/"service","untrusted")
            m.write(d/"core","untrusted")
            m.restore_snapshot(p,d)
            self.assertEqual(m.binary(p).read_text(),"verified")
            self.assertEqual(m.unitpath(p).read_text(),m.service_text(p))
            m.write(d/"config/meta.json","{}")
            with self.assertRaises(m.Failure):m.restore_snapshot(p,d)

    def test_refuse_symlink(self):
        with tempfile.TemporaryDirectory() as t:
            f=Path(t)/"link"
            f.symlink_to(__file__)
            with self.assertRaises(m.Failure):m.trusted_path(f)

    def test_network_change_rollback(self):
        old=dict(port=20000,clients=[],core_version=m.CORE_VERSION)
        with tempfile.TemporaryDirectory() as t,ExitStack() as stack:
            stack.enter_context(patch.object(m,"ROOT",Path(t)))
            m.write(m.meta("snell"),m.jd(old))
            for key in ("owned","is_active","require_upgrade","free_port","run","verify_config","config_text"):
                stack.enter_context(patch.object(m,key,return_value="ok"))
            stack.enter_context(patch.object(m,"prompt",side_effect=["1","30000"]))
            stack.enter_context(patch.object(m,"save_snapshot",return_value="verified"))
            stack.enter_context(patch.object(m,"start_check",side_effect=m.Failure("network hook failed")))
            restore=stack.enter_context(patch.object(m,"restore_snapshot"))
            confirm=stack.enter_context(patch.object(m,"confirm"))
            with self.assertRaises(m.Failure):m.modify("snell")
            confirm.assert_not_called()
            restore.assert_called_once_with("snell","verified","ok",core_version=m.CORE_VERSION)

    def test_egress_import_uses_membership_not_clash_policy_name(self):
        rules = m.parse_egress_rules(
            "payload:\n  - 'DOMAIN,gspe1-ssl.ls.apple.com,US'\n"
            "  - IP-CIDR6,2606:4700::/32,IPv6,no-resolve // IPv6 only"
        )
        self.assertEqual(rules, [
            {"domain": ["gspe1-ssl.ls.apple.com"]}, {"ip_cidr": ["2606:4700::/32"]}
        ])
        self.assertEqual(m.parse_egress_rules("payload:\n - +.apple.com", "domain"),
                         [{"domain_suffix": ["apple.com"]}])
        for text in ("IP-CIDR,1.1.1.1/32", "IP-CIDR6,::/0", "MATCH,IPV6", "SRC-IP-CIDR,::1"):
            with self.subTest(text=text), self.assertRaises(m.Failure):
                m.parse_egress_rules(text)

    def test_view_egress_rules_shows_cached_domains_and_networks_by_source(self):
        policy = {
            "local": m.parse_egress_rules("DOMAIN,gspe1-ssl.ls.apple.com\nIP-CIDR6,2606:4700::/32"),
            "sources": {
                "https://rules.example/hidden-token/list.txt?key=private": {
                    "behavior": "classical",
                    "rules": m.parse_egress_rules("DOMAIN-SUFFIX,example.org\nIP-CIDR6,2001:4860::/32"),
                },
                "https://another.example/rules": {
                    "behavior": "domain",
                    "rules": m.parse_egress_rules("apple.com", "domain"),
                },
            },
        }
        with patch.object(m, "load_egress_policy", return_value=policy), patch.object(
            m, "menu_choice", side_effect=["1", "0"]
        ), patch.object(m, "download_egress_rules") as download, patch.object(
            m, "menu_result"
        ), patch("builtins.print") as output:
            m.ipv6_egress_menu()
        lines = [call.args[0] for call in output.call_args_list if call.args]
        self.assertIn("仅对 Rkit 节点转发的流量生效。默认走 IPv4，白名单内的目标走 IPv6。", lines)
        start = lines.index("本地规则")
        self.assertEqual(lines[start:start+8], [
            "本地规则", "  DOMAIN  gspe1-ssl.ls.apple.com", "  IP-CIDR6  2606:4700::/32",
            "远程规则 1（rules.example）", "  DOMAIN-SUFFIX  example.org", "  IP-CIDR6  2001:4860::/32",
            "远程规则 2（another.example）", "  DOMAIN  apple.com",
        ])
        self.assertNotIn("hidden-token", str(lines))
        self.assertNotIn("key=private", str(lines))
        download.assert_not_called()

    def test_egress_apply_migrates_old_configuration_and_rolls_back_on_failure(self):
        with tempfile.TemporaryDirectory() as directory, ExitStack() as stack:
            root = Path(directory)
            for key in ("ROOT", "BIN", "UNIT"):
                stack.enter_context(patch.object(m, key, root/key))
            for key in ("trusted_path", "check_ipv6_egress", "verify_config"):
                stack.enter_context(patch.object(m, key))
            stack.enter_context(patch.object(m, "confirm", return_value=True))
            stack.enter_context(patch.object(m, "is_active", return_value=True))
            restart = stack.enter_context(patch.object(m, "start_check"))
            state = {"backend": "sing-box", "core_version": m.CORE_VERSION, "version": "5",
                     "port": 43000, "password": "abcdefghijklmnop"}
            m.write(m.meta("snell"), m.jd(state))
            m.write(m.binary("snell"), b"installed")
            m.write(m.unitpath("snell"), m.service_text("snell"))
            previous = m.jd(m.legacy_egress_config(json.loads(m.config_text("snell", state, m.cfgdir("snell")))))
            m.write(m.conf("snell"), previous)
            policy = {"local": m.parse_egress_rules("DOMAIN,gspe1-ssl.ls.apple.com"), "sources": {}}
            restart.side_effect = [m.Failure("restart failed"), None]
            with self.assertRaisesRegex(m.Failure, "restart failed"):
                m.apply_egress_policy(policy)
            self.assertEqual(m.conf("snell").read_text(), previous)
            self.assertFalse(m.egress_policy_path().exists())
            restart.side_effect = None
            m.apply_egress_policy(policy)
            self.assertEqual(m.load_egress_policy(), policy)
            self.assertIn("ipv6-whitelist", m.conf("snell").read_text())

    def test_private_route(self):
        c=m.sb_config({},dict(clients=["192.0.2.1/32"]))
        rules=c["route"]["rules"]
        self.assertTrue(rules[0]["invert"])
        self.assertEqual(rules[1]["action"],"resolve")
        self.assertTrue(any("169.254.0.0/16" in r.get("ip_cidr",[]) for r in rules))
        self.assertTrue(any(r.get("ip_is_private") for r in rules))

class ServerAddressTests(unittest.TestCase):
    def setUp(self):
        stack=ExitStack()
        self.addCleanup(stack.close)
        stack.enter_context(patch.dict(m.os.environ,{"SSH_CONNECTION":"","RKIT_NO_IP_LOOKUP":"0"}))
        stack.enter_context(patch.object(m.shutil,"which",return_value="/usr/bin/curl"))
        self.route=stack.enter_context(patch.object(m,"route_address",return_value=None))
        self.run=stack.enter_context(patch.object(m,"run",return_value=SimpleNamespace(stdout="8.8.4.4\n")))
        self.confirm=stack.enter_context(patch.object(m,"confirm",return_value=True))
        self.prompt=stack.enter_context(patch.object(m,"prompt",side_effect=AssertionError("unexpected prompt")))

    def test_ssh_server_not_client(self):
        m.os.environ["SSH_CONNECTION"]="9.9.9.9 51000 8.8.8.8 22"
        self.assertEqual(m.server_address(),"8.8.8.8")
        self.route.assert_not_called()
        self.run.assert_not_called()

    def test_decline_detected_address(self):
        self.route.return_value="8.8.8.8"
        self.confirm.return_value=False
        self.prompt.side_effect=["node.example.org"]
        self.assertEqual(m.server_address(),"node.example.org")
        self.confirm.assert_called_once_with("公网 IP 8.8.8.8，使用此地址？")

    def test_no_public_ssh(self):
        m.os.environ["SSH_CONNECTION"]="9.9.9.9 51000 10.0.0.7 22"
        self.route.side_effect=["8.8.8.8"]
        self.assertEqual(m.server_address(),"8.8.8.8")
        self.run.assert_not_called()

    def test_nat(self):
        self.route.side_effect=["10.0.0.1",None]
        self.assertEqual(m.server_address(),"8.8.4.4")
        self.assertIn("-4",self.run.call_args.args[0])

    def test_hy2_v6(self):
        self.route.side_effect=[None,"2606:4700:4700::1111"]
        self.prompt.side_effect=["",""]
        with patch.object(m,"choose_port",return_value=12345),patch.object(m,"secret_input",return_value="test-credential"),patch.object(m,"confirm",side_effect=[True,False]):
            info=m.collect("hy2","2")
        self.assertEqual(info["clients"],[])
        self.assertEqual(info["listen"],"::")
        self.assertEqual(info["sni"],"www.bing.com")
        self.assertEqual(info["server"],"2606:4700:4700::1111")
        self.run.assert_not_called()

    def test_blank_retries_in_place(self):
        self.route.side_effect=[None,None,"8.8.8.8"]
        self.prompt.side_effect=[""]
        self.assertEqual(m.server_address(),"8.8.8.8")

    def test_invalid_endpoint(self):
        for x in ("","127.0.0.1","169.254.1.1","100.64.0.1","224.0.0.1","::1","fe80::1","ff02::1","<html>"):
            self.assertIsNone(m.public_ip(x,6 if ":" in x else 4))
        self.route.return_value="192.168.1.1"
        self.run.return_value.stdout="::1"
        self.prompt.side_effect=["node.example.org"]
        self.assertEqual(m.server_address((4,)),"node.example.org")

    def test_no_lookup(self):
        m.os.environ["RKIT_NO_IP_LOOKUP"]="1"
        self.route.return_value="10.0.0.1"
        self.prompt.side_effect=["node.example.org"]
        self.assertEqual(m.server_address(),"node.example.org")
        self.run.assert_not_called()

    def test_blank_sources_allow_all(self):
        self.prompt.side_effect=[""]
        self.assertEqual(m.client_networks(),[])
        self.prompt.assert_called_once()


class BBRTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(m, "BBR_FILE", directory/"test.conf"))
        stack.enter_context(patch.object(m, "UNIT", directory/"units"))
        self.ensure_boot = stack.enter_context(patch.object(m, "ensure_bbr_boot"))
        self.queue = "fq_codel"
        self.current = "reno"
        self.available = "reno cubic bbr"
        self.confirm = stack.enter_context(patch.object(m, "confirm", return_value=True))
        stack.enter_context(patch.object(m, "need"))
        self.cli = stack.enter_context(patch.object(m, "run", side_effect=self.command))

    def command(self, args, check=True):
        if args[:2] == ["systemctl", "show"]:
            return SimpleNamespace(stdout="enabled")
        if args == ["modprobe", "sch_fq"]:
            return
        if args == ["sysctl", "-n", m.QDISC]:
            return SimpleNamespace(stdout=self.queue)
        if args[:2] == ["sysctl", "-w"] and args[2].startswith(m.QDISC+"="):
            self.queue = args[2].split("=")[1]
            return
        if args == ["sysctl", "-n", m.TCP_CC]:
            return SimpleNamespace(stdout=self.current)
        if args == ["sysctl", "-n", m.TCP_AVAILABLE]:
            return SimpleNamespace(stdout=self.available)
        if args[:2] == ["sysctl", "-w"]:
            self.assertEqual(args[2].split("=")[0], m.TCP_CC)
            self.current = args[2].split("=")[1]
            return
        if args == ["modprobe", "tcp_bbr"]:
            return
        self.fail(args)

    def test_menu_displays_bbr_state_before_first_choice(self):
        with patch.object(m,"bbr_status") as status, patch.object(m,"menu_choice") as choice:
            def exit_menu(*args):
                status.assert_called_once_with()
                return "0"
            choice.side_effect=exit_menu
            m.bbr_menu()

    def test_read_only(self):
        with patch.object(m, "prompt", side_effect=["1", "0"]):
            m.bbr_menu()
        self.assertTrue(all(c.args[0][:2]==["sysctl","-n"] for c in self.cli.call_args_list))
        self.assertFalse(m.BBR_FILE.exists())

    def test_restore_non_default(self):
        m.set_bbr(True)
        self.assertEqual(m.bbr_saved(), (("reno","fq_codel"), ("bbr","fq")))
        m.set_bbr(True)
        m.set_bbr(False)
        self.assertEqual(self.current, "reno")
        self.assertEqual(m.bbr_saved(),(("reno","fq_codel"),("reno","fq_codel")))
        self.ensure_boot.assert_called()
        self.assertEqual(self.queue, "fq_codel")

    def test_queue_only_upgrade(self):
        self.current = "bbr"
        m.set_bbr(True)
        self.assertEqual(self.queue, "fq")
        m.set_bbr(False)
        self.assertEqual((self.current,self.queue), ("cubic","fq_codel"))

        for enable in (True, False, True):
            m.set_bbr(enable)
            self.assertEqual(m.bbr_saved()[0], ("bbr", "fq_codel"))
            self.assertEqual(self.queue, "fq" if enable else "fq_codel")

    def test_tcp_failure_restores_queue(self):
        original = self.command
        def fail(args, **kwargs):
            if args == ["sysctl","-w",m.TCP_CC+"=bbr"]:
                raise m.Failure("unsupported")
            return original(args, **kwargs)
        self.cli.side_effect = fail
        with self.assertRaises(m.Failure):
            m.set_bbr(True)
        self.assertEqual(self.queue, "fq_codel")
        self.assertFalse(m.BBR_FILE.exists())

    def test_external_bbr(self):
        self.queue = "fq"
        self.current = "bbr"
        m.set_bbr(False)
        self.assertEqual(self.current, "cubic")
        m.set_bbr(True)
        self.assertEqual(self.current, "bbr")
        self.assertEqual(m.bbr_saved(),(("bbr","fq"),("bbr","fq")))

    def test_cancel_before_module_load(self):
        self.available = "reno"
        self.confirm.return_value = False
        m.set_bbr(True)
        self.assertEqual(self.current, "reno")
        self.assertFalse(m.BBR_FILE.exists())
        self.assertTrue(all(c.args[0][1]=="-n" for c in self.cli.call_args_list))

    def test_missing_bbr(self):
        self.available = "reno"
        with self.assertRaises(m.Failure):
            m.set_bbr(True)
        self.cli.assert_any_call(["modprobe", "tcp_bbr"])
        self.assertEqual(self.current, "reno")
        self.assertFalse(m.BBR_FILE.exists())

    def test_persistence_rollback(self):
        with patch.object(m, "write", side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                m.set_bbr(True)
        self.assertEqual(self.current, "reno")
        self.assertIsNone(m.bbr_saved())
        self.assertEqual(self.queue, "fq_codel")

    def test_persist_bbr_when_already_active(self):
        self.current,self.queue="bbr","fq"
        m.set_bbr(True)
        self.assertEqual(m.bbr_saved(),(("bbr","fq"),("bbr","fq")))
        self.ensure_boot.assert_called_once()

    def test_boot_unit_applies_saved_values_after_system_sysctl(self):
        text=m.bbr_service_text()
        self.assertIn("After=systemd-modules-load.service systemd-sysctl.service",text)
        self.assertIn("ExecStart=/usr/bin/env sysctl -p "+str(m.BBR_FILE),text)
        self.assertIn("WantedBy=multi-user.target",text)

    def test_boot_enable_failure_rolls_back_active_values_and_config(self):
        self.ensure_boot.side_effect=m.Failure("systemd 启用失败")
        with self.assertRaises(m.Failure):
            m.set_bbr(True)
        self.assertEqual((self.current,self.queue),("reno","fq_codel"))
        self.assertIsNone(m.bbr_saved())

    def test_external_change(self):
        m.set_bbr(True)
        self.current = "cubic"
        with self.assertRaises(m.Failure):
            m.set_bbr(False)
        self.assertEqual(self.current, "cubic")
        m.BBR_FILE.write_text("external")
        with self.assertRaises(m.Failure):
            m.set_bbr(True)
        self.assertEqual(m.BBR_FILE.read_text(), "external")

if __name__=="__main__":unittest.main()
