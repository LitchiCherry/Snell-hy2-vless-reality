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
            stack.enter_context(patch.object(m,"prompt",side_effect=["5","0","4","0"]))
            export=stack.enter_context(patch.object(m,"export_menu"))
            m.main()
            export.assert_called_once()
            self.assertEqual(target.read_bytes(),Path(m.__file__).read_bytes())
            self.assertEqual(target.stat().st_mode & 0o777,0o755)
            with patch.object(m,"copy") as copy:
                m.install_shortcut()
                copy.assert_not_called()

    def test_status_labels_and_alignment(self):
        with patch.object(m,"owned",side_effect=lambda p:p=="hy2"), \
             patch.object(m,"old_owned",return_value=False), \
             patch.object(m,"read_meta",return_value={"port":443,"core_version":"1.2.3"}), \
             patch.object(m,"is_active",return_value=True), \
             patch.object(m,"ext",return_value=None), patch("builtins.print") as output:
            m.status()
        self.assertEqual([call.args[0].strip() for call in output.call_args_list],[
            "协议状态","Snell                  未安装","Hysteria2              运行中（Rkit）  UDP 443",
            "VLESS REALITY (Vision) 未安装"])

    def test_confirmation_default_yes(self):
        for answer, expected in (("", True), ("y", True), ("n", False)):
            with patch.object(m,"prompt",return_value=answer) as prompt:
                self.assertEqual(m.confirm("继续？"),expected)
                prompt.assert_called_once_with("继续？ [y/n]")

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
    def test_old_metadata(self):
        d={"version":"6.0.0","password":"abcdefghijklmnop","mode":"default","port":12345,"server":"127.0.0.1"}
        c=m.normalize_old("snell",d)
        self.assertEqual("6",c["version"]);self.assertEqual(d["port"],c["port"]);self.assertEqual(d["password"],c["password"])
        self.assertEqual("sing-box",c["backend"]);self.assertNotIn("backend",d)
    def test_legacy_version_without_execution(self):
        with tempfile.TemporaryDirectory() as t:
            d=Path(t);c=d/"snell-server.conf";b=d/"snell-server"
            c.write_text("[snell-server]\nlisten = 0.0.0.0:12345\npsk = abcdefghijklmnop\nipv6 = false\n")
            b.touch()
            with patch.dict(m.LEGACY,{"snell":("snell.service",c,b)}),patch.object(m,"run") as run,patch.object(m,"prompt",return_value="6"),patch.object(m,"trusted_path") as check:
                info=m.legacy_snell_meta()
                run.assert_not_called()
                self.assertEqual(check.call_count,2)
                self.assertEqual("6",info["version"])
                self.assertEqual("6",m.normalize_old("snell",info)["version"])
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
            self.assertIn("]:12345,20000-20100/",m.share_uri("hy2",hy2))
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
        ), patch.object(m,"prompt",side_effect=["38400","38405"]), patch.object(m,"need"), patch.object(
            m,"listening",return_value=set()
        ), patch.object(m,"check_port_range") as free, patch.object(
            m,"run",return_value=SimpleNamespace(returncode=1)
        ), patch.object(m,"certificate_pin",return_value="a"*64):
            node=m.collect("hy2",None,"2")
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
        ), patch.object(m,"prompt",side_effect=["wrong","8443","1443","400","450","1443","8443"]), patch.object(
            m,"need"
        ), patch.object(m,"listening",return_value=set()), patch.object(m,"check_port_range"), patch.object(
            m,"run",return_value=SimpleNamespace(returncode=1)
        ):
            node=m.collect("hy2",None,"2")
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
                               "listening":set(),"check_port_range":None,"confirm":True,
                               "save_snapshot":None,"is_active":True,"start_check":None,
                               "run":SimpleNamespace(returncode=1)}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            stack.enter_context(patch.object(m,"prompt",side_effect=["20000","20100"]))
            export=stack.enter_context(patch.object(m,"export_menu",side_effect=lambda p:self.assertEqual(m.read_meta(p)["hop"],[20000,20100])))
            m.set_hopping()
            export.assert_called_once_with("hy2")

    def test_export_menu_select(self):
        rec={"version":"5","port":12345,"password":"abcdefghijklmnop","server":"127.0.0.1"}
        with patch.object(m,"prompt",side_effect=["1","2","y","0","0"]),patch.object(m,"node_metadata",return_value=rec),patch.object(m,"export_nodes") as out:
            m.export_menu();out.assert_called_once_with([("snell",rec)],"loon")
        with patch.object(m,"prompt",side_effect=["1","y","0"]),patch.object(m,"node_metadata",return_value=rec),patch.object(m,"export_nodes") as out:
            m.export_menu("snell");out.assert_called_once_with([("snell",rec)],"mihomo")
    def test_hy2_menu_exposes_hopping_option(self):
        with patch.object(m,"prompt",side_effect=["9","0"]), patch.object(m,"set_hopping") as hopping, patch("builtins.print") as output:
            m.menu_protocol("hy2")
        output.assert_any_call("9 设置 UDP 跳跃端口")
        hopping.assert_called_once_with()

    def test_export_back_redraws_parent(self):
        with patch.object(m,"prompt",side_effect=["2","0","0"]), patch.object(m,"menu_screen") as screen:
            m.export_menu()
        self.assertEqual([c.args[0] for c in screen.call_args_list],[
            "选择导出节点","选择导出格式","选择导出节点"])

    def test_uninstall_refuses_to_remove_running_node(self):
        with ExitStack() as stack:
            for name,value in {"owned":True,"require_upgrade":None,"confirm":True,
                               "save_snapshot":Path("/backup"),"is_active":True,
                               "run":SimpleNamespace(returncode=0),"start_check":None}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            remove=stack.enter_context(patch.object(m.shutil,"rmtree"))
            with self.assertRaisesRegex(m.Failure,"卸载未完成"):
                m.uninstall("hy2")
            remove.assert_not_called()

    def test_uninstall_keeps_stopped_node_on_firewall_failure(self):
        with ExitStack() as stack:
            for name,value in {"owned":True,"require_upgrade":None,"confirm":True,
                               "save_snapshot":Path("/backup"),"is_active":False,
                               "run":SimpleNamespace(returncode=1)}.items():
                stack.enter_context(patch.object(m,name,return_value=value))
            hook=stack.enter_context(patch.object(m,"network_hook",side_effect=m.Failure("规则已变更")))
            restart=stack.enter_context(patch.object(m,"start_check"))
            remove=stack.enter_context(patch.object(m.shutil,"rmtree"))
            with self.assertRaisesRegex(m.Failure,"服务已停止，卸载未完成"):
                m.uninstall("hy2")
            hook.assert_called_once_with("hy2",False)
            restart.assert_not_called()
            remove.assert_not_called()

    def test_lifecycle_isolation(self):
        # Exercise manager mutation paths without host systemd or firewall.
        with tempfile.TemporaryDirectory() as t, ExitStack() as stack:
            dest=Path(t)
            for key in ("ROOT","BIN","UNIT","BACKUP","CACHE","SHORTCUT"):
                stack.enter_context(patch.object(m,key,dest/key))
            for key, val in {"trusted_path":None,"ext":None,"listening":set(),"confirm":True,"is_active":True,"show":None,"verify_config":None,"install_shortcut":None,"start_check":None,"apply_hop":None,"need":None}.items():
                stack.enter_context(patch.object(m,key,return_value=val))
            run=stack.enter_context(patch.object(m,"run",return_value=SimpleNamespace(returncode=0,stdout="")))
            def fake_stage(p,v,d):m.write(d,b"same-core",0o755)
            stack.enter_context(patch.object(m,"stage_binary",side_effect=fake_stage))
            def collect(p,b,v):
                return dict(clients=[],version=v,core_version=m.CORE_VERSION,backend="sing-box",server="127.0.0.1",port=20001+list(m.PROTO).index(p),password="abcdefghijklmnop",mode="default",sni="localhost",uuid="123e4567-e89b-12d3-a456-426614174000",target="localhost",target_port=443,private="test",public="test",shortid="12")
            stack.enter_context(patch.object(m,"collect",side_effect=collect))
            stack.enter_context(patch.object(m,"version_select",side_effect=lambda p:{"snell":"6","hy2":"2","reality":"vision"}[p]))
            stack.enter_context(patch.object(m,"make_cert",side_effect=lambda d,s:(m.write(d/"cert.pem","cert"),m.write(d/"key.pem","key"))))
            def state(p):return {str(f):f.read_bytes() for f in [*m.cfgdir(p).rglob("*"),*m.bindir(p).rglob("*"),m.unitpath(p)] if f.is_file()}
            for p in m.PROTO:
                before={q:state(q) for q in m.PROTO if q!=p};m.new_install(p)
                self.assertEqual(before,{q:state(q) for q in before})
            for p in m.PROTO:
                other={q:state(q) for q in m.PROTO if q!=p}
                run.reset_mock()
                with patch.object(m,"prompt",side_effect=["1","30001"]):m.modify(p)
                self.assertEqual(other,{q:state(q) for q in other})
                m.update(p);self.assertEqual(other,{q:state(q) for q in other})
                with patch.object(m,"is_active",side_effect=[False,False]):
                    m.uninstall(p)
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
            for key in ("owned","is_active","confirm","require_upgrade","free_port","run","verify_config","config_text"):
                stack.enter_context(patch.object(m,key,return_value="ok"))
            stack.enter_context(patch.object(m,"prompt",side_effect=["1","30000"]))
            stack.enter_context(patch.object(m,"save_snapshot",return_value="verified"))
            stack.enter_context(patch.object(m,"start_check",side_effect=m.Failure("network hook failed")))
            restore=stack.enter_context(patch.object(m,"restore_snapshot"))
            with self.assertRaises(m.Failure):m.modify("snell")
            restore.assert_called_once_with("snell","verified","ok")

    def test_private_route(self):
        c=m.sb_config({},dict(clients=["192.0.2.1/32"]))
        rules=c["route"]["rules"]
        self.assertTrue(rules[0]["invert"])
        self.assertEqual(rules[1]["action"],"resolve")
        self.assertIn("169.254.0.0/16",rules[-1]["ip_cidr"])
        self.assertTrue(rules[-2]["ip_is_private"])

    def test_export_declined(self):
        with patch.object(m,"prompt",side_effect=["1","n","0"]),patch.object(m,"node_metadata",return_value={"password":"secret"}),patch.object(m,"export_nodes") as out:
            m.export_menu("snell")
            out.assert_not_called()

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
        self.prompt.side_effect=[""]
        with patch.object(m,"choose_port",return_value=12345),patch.object(m,"client_networks",side_effect=AssertionError("unexpected source prompt")),patch.object(m,"secret_input",return_value="test-credential"),patch.object(m,"confirm",side_effect=[True,False]):
            info=m.collect("hy2",None,"2")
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

    def test_sources_must_be_explicit(self):
        self.prompt.side_effect=["","all"]
        self.assertEqual(m.client_networks(),[])
        self.assertEqual(self.prompt.call_count,2)


class BBRTests(unittest.TestCase):
    def setUp(self):
        stack = ExitStack()
        self.addCleanup(stack.close)
        directory = Path(stack.enter_context(tempfile.TemporaryDirectory()))
        stack.enter_context(patch.object(m, "BBR_FILE", directory/"test.conf"))
        self.queue = "fq_codel"
        self.current = "reno"
        self.available = "reno cubic bbr"
        self.confirm = stack.enter_context(patch.object(m, "confirm", return_value=True))
        stack.enter_context(patch.object(m, "need"))
        self.cli = stack.enter_context(patch.object(m, "run", side_effect=self.command))

    def command(self, args, check=True):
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
        self.assertFalse(m.BBR_FILE.exists())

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
        self.assertIsNone(m.bbr_saved())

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
