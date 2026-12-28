import importlib.util
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("manager",Path(__file__).resolve().parents[1]/"proxy.py")
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)

class Regression(unittest.TestCase):
    def test_lock_matches(self):
        d=json.loads((Path(__file__).resolve().parents[1]/"assets.lock.json").read_text())
        self.assertEqual(d,m.LOCK)
        self.assertEqual(19,len(d["assets"]))
        for a in d["assets"]:
            self.assertRegex(a["sha256"],r"^[0-9a-f]{64}$")
            self.assertEqual(a["mirror"],a["protocol"]!="snell")
    def test_arch(self):
        self.assertEqual("6.0.0",m.asset("snell","6.0.0","amd64")["version"])
        with self.assertRaises(m.Failure):m.asset("snell","6.0.0","armv7")
    def test_config_separation(self):
        self.assertEqual(3,len({m.conf(p) for p in m.PROTO}))
        self.assertEqual(3,len({m.service(p) for p in m.PROTO}))
        self.assertEqual(3,len({m.binary(p) for p in m.PROTO}))
        self.assertNotIn("iptables",m.service_text("hy2"))
        self.assertNotIn("xray",m.service_text("snell"))
        self.assertNotIn("hysteria",m.service_text("reality"))
    def test_port(self):
        for x in [0,65536,"x","22.5"]:
            with self.assertRaises(m.Failure):m.validate_port(x)
        self.assertEqual(443,m.validate_port("443"))
        with patch.object(m,"listening",return_value={("udp",12345)}),patch.object(m,"ext",return_value=None),patch.object(m,"owned",return_value=False):
            with self.assertRaises(m.Failure):m.free_port(12345)
            m.free_port(12346)
    def test_port_stopped(self):
        with patch.object(m,"listening",return_value=set()),patch.object(m,"ext",return_value=None),patch.object(m,"owned",return_value=False),patch.object(m,"configured_port",side_effect=lambda p:12345 if p=="snell" else None):
            with self.assertRaises(m.Failure):m.free_port(12345)
    def test_snell(self):
        d=dict(port=12345,password="abcdefghijklmnopqrstuvwxyz",version="6.0.0",mode="unshaped")
        self.assertIn("mode = unshaped",m.snell_config(d))
        d["version"]="5.0.1"; self.assertNotIn("mode",m.snell_config(d))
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
            cache=Path(tmp); a=m.asset("hy2","2.14.1","amd64")
            (cache/a["name"]).write_bytes(b"wrong")
            with patch.object(m,"CACHE",cache),patch.object(m,"ASSET_DIR",None):
                with self.assertRaises(m.Failure):m.obtain(a)
    def test_private_write(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/"secret";m.write(f,"private")
            self.assertEqual(0o600, f.stat().st_mode & 0o777)
            self.assertEqual("private",f.read_text())
    def test_external_install_never_touches_config(self):
        with patch.object(m,"owned",return_value=False),patch.object(m,"ext",return_value=("snell.service",Path("/etc/snell/snell-server.conf"),Path("/usr/local/bin/snell-server"))),patch.object(m,"stage_binary") as install:
            with self.assertRaises(m.Failure):m.new_install("snell")
            install.assert_not_called()
    def test_xray_config(self):
        d=m.reality_config({"port":12345,"uuid":"a","shortid":"12","target":"www.debian.org","target_port":443,"sni":"www.debian.org","private":"b"})
        self.assertEqual("xtls-rprx-vision",d["inbounds"][0]["settings"]["clients"][0]["flow"])
        self.assertEqual("www.debian.org:443",d["inbounds"][0]["streamSettings"]["realitySettings"]["target"])
if __name__=="__main__":unittest.main()
