import json
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from test_proxy import m


def result(stdout="", rc=0):
    return SimpleNamespace(stdout=stdout, returncode=rc)


class Firewall(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        for obj, name, value in [(m, "ROOT", Path(tmp.name)), (m.shutil, "which", lambda cmd: None)]:
            ctx = patch.object(obj, name, value)
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_ufw_lifecycle(self):
        rules = ["ufw allow 22/tcp", "ufw allow 2020/udp comment 'existing'"]
        def cli(args, **kwargs):
            if args == ["ufw", "show", "added"]:
                return result("\n".join(rules))
            if args[:2] == ["ufw", "allow"]:
                rules.append(" ".join(args))
            else:
                self.assertEqual(args[:3], ["ufw", "--force", "delete"])
                rules.remove("ufw "+" ".join(args[3:]))
            return result()
        original = rules.copy()
        with patch.object(m,"firewall_targets",return_value=[["ufw"]]),patch.object(m,"run",side_effect=cli):
            m.sync_firewall("hy2",dict(port=2020))
            m.sync_firewall("snell",dict(port=2020))
            for _ in range(2):
                m.sync_firewall("hy2",dict(port=3030,hop=[4000,5000]))
            self.assertEqual(len(rules),4)
            self.assertIn("3030/udp",rules[-1])
            m.sync_firewall("hy2",dict(port=6060))
            self.assertNotIn("3030/udp",str(rules))
            m.sync_firewall("hy2")
            self.assertIn("2020/tcp",rules[-1])
            m.sync_firewall("snell")
            self.assertEqual(rules,original)

    def test_partial_add_rollback(self):
        calls=[]
        def rule(r,remove=False):
            calls.append((r["target"][0],remove))
            if r["target"]==["ip6tables"]:raise m.Failure("error")
            return True
        with patch.object(m,"firewall_targets",return_value=[["iptables"],["ip6tables"]]),patch.object(m,"firewall_rule",side_effect=rule):
            with self.assertRaises(m.Failure):m.sync_firewall("snell",dict(port=2000))
            self.assertEqual(calls,[("iptables",False),("ip6tables",False),("iptables",True)])
            self.assertEqual(json.loads((m.ROOT/".firewall-snell.json").read_text()),[])

    def test_firewalld_existing_runtime_port(self):
        entries=set()
        def cli(args, **kwargs):
            self.assertIn("--zone=public",args)
            key=("--permanent" in args,args[-1].split("=",1)[1])
            if args[-1].startswith("--query-port="):return result(rc=int(key[0]))
            if args[-1].startswith("--query-rich-rule="):return result(rc=int(key not in entries))
            self.assertTrue(key[0])
            if args[-1].startswith("--add-rich-rule="):entries.add(key)
            else:entries.remove(key)
            return result()
        targets=[["firewalld","public",s] for s in ("runtime","permanent")]
        with patch.object(m,"firewall_targets",return_value=targets),patch.object(m,"run",side_effect=cli):
            m.sync_firewall("reality",dict(port=443))
            self.assertEqual(len(entries),1)
            m.sync_firewall("reality")
            self.assertFalse(entries)

    def test_nft_handle(self):
        r=dict(target=["nft","filter","input"],proto="udp",port=5000,tag="Rkit-hy2-test")
        rule=dict(handle=43,comment=r["tag"],expr=[{"match":{"op":"==","left":{"payload":{"protocol":"udp","field":"dport"}},"right":5000}},{"accept":None}])
        with patch.object(m,"run") as run:
            run.return_value=result(json.dumps({"nftables":[{"rule":rule}]}))
            m.firewall_rule(r,True)
            run.assert_called_with(["nft","delete","rule","inet","filter","input","handle","43"])
            rule["expr"]=[]
            run.return_value=result(json.dumps({"nftables":[{"rule":rule}]}))
            with self.assertRaises(m.Failure):m.firewall_rule(r,True)

    def test_iptables_tag(self):
        r=dict(target=["iptables"],proto="tcp",port=443,tag="Rkit-reality-test")
        with patch.object(m,"run",side_effect=[result(rc=1),result(),result(),result(),result()]) as run:
            m.firewall_rule(r)
            m.firewall_rule(r,True)
            calls=[c.args[0] for c in run.call_args_list]
            self.assertEqual([a[3] for a in calls],["-C","-S","-A","-C","-D"])
            for args in calls:
                if args[3]!="-S":self.assertIn(r["tag"],args)

    def test_terminal_drop(self):
        r=dict(target=["iptables"],proto="tcp",port=443,tag="Rkit-reality-test")
        lines="-A INPUT -s 192.0.2.0/24 -j DROP\n-A INPUT -j DROP"
        with patch.object(m,"run",side_effect=[result(rc=1),result(lines),result()]) as run:
            m.firewall_rule(r)
            self.assertEqual(run.call_args.args[0][3:6],["-I","INPUT","2"])

    def test_changed_port_failure_keeps_old_rule(self):
        with patch.object(m,"firewall_targets",return_value=[["iptables"]]),patch.object(m,"firewall_rule",return_value=True) as rule:
            m.sync_firewall("snell",dict(port=2000))
            rule.side_effect=m.Failure("add failed")
            with self.assertRaises(m.Failure):m.sync_firewall("snell",dict(port=3000))
            records=json.loads((m.ROOT/".firewall-snell.json").read_text())
            self.assertEqual([r["port"] for r in records],[2000])

    def test_nft_drift(self):
        m.write(m.ROOT/".table-shv_hy2","original")
        with patch.object(m,"run",side_effect=[result("table inet shv_hy2"),result("changed")]) as run,patch.object(m,"need"):
            with self.assertRaises(m.Failure):m.nft_owned_table("shv_hy2")
            self.assertEqual(run.call_count,2)

    def test_invalid_source(self):
        with self.assertRaises(ValueError):
            m.source_table("hy2",dict(port=12345,clients=["not a network"]))
        rules=m.source_table("hy2",dict(port=12345,clients=["192.0.2.1","2001:db8::/48"]))
        self.assertIn("ip6 saddr",rules)
        self.assertIn("udp dport 12345 drop",rules)

    def test_node_hooks_do_not_open_or_remove_allow_rules(self):
        m.write(m.meta("hy2"),m.jd({"port":443,"hop":[38400,38500]}))
        with patch.object(m,"nft_owned_table"), patch.object(m,"apply_hop") as hopping, patch.object(
            m,"sync_firewall",side_effect=AssertionError("node hooks must not manage port allowances")
        ):
            m.network_hook("hy2",True)
            m.network_hook("hy2",False)
        self.assertEqual(len(hopping.call_args_list),2)
        hopping.assert_called_with(remove=True)

    def test_manual_allow_is_independent_and_reuses_record(self):
        with patch.object(m,"firewall_targets",return_value=[["ufw"]]), patch.object(
            m,"confirm",side_effect=[False,True,True]
        ), patch.object(m,"firewall_rule",return_value=True) as rule:
            m.add_manual_port(38405,"udp")
            rule.assert_not_called()
            m.add_manual_port(38405,"udp")
            m.add_manual_port(38405,"udp")
        records=json.loads((m.ROOT/".firewall-manual.json").read_text())
        self.assertEqual(len(records),1)
        self.assertEqual(records[0]["port"],38405)
        self.assertEqual(records[0]["proto"],"udp")
        self.assertEqual(rule.call_args.args[0],records[0])
        self.assertFalse((m.ROOT/".firewall-hy2.json").exists())

    def test_hy2_redirect_matches_port_inside_range(self):
        rules = "table inet shv_hy2 {\n chain prerouting {\n  udp dport 38000-38500 redirect to :443\n }\n}\n"
        with patch("builtins.print") as output:
            m.show_hy2_redirects(rules,38405)
            output.assert_called_once_with("HY2 实际跳跃规则  UDP 38000-38500 → UDP 443（UDP 38405 在范围内）")
        with patch("builtins.print") as output:
            m.show_hy2_redirects(rules,38501)
            output.assert_called_once_with("HY2 实际跳跃规则  UDP 38000-38500 → UDP 443（UDP 38501 不在范围内）")

    def test_port_query_uses_read_only_commands(self):
        with patch.object(m.shutil,"which",return_value=True), patch.object(
            m,"run",side_effect=[result("listener"),result("",1),
                                 result("zones"),result("nft rule"),result("ipv4"),result("ipv6")]
        ) as run, patch("builtins.print") as output:
            m.port_query()
        self.assertEqual([c.args[0] for c in run.call_args_list],[
            ["ss","-lntu"],
            ["firewall-cmd","--get-active-zones"],["firewall-cmd","--list-all-zones"],
            ["nft","-nn","list","ruleset"],["iptables","-w","5","-S"],
            ["ip6tables","-w","5","-S"]])
        output.assert_any_call("查询失败（退出码 1）。")
        output.assert_any_call("ipv6")

    def test_ufw_add_uses_explicit_protocol(self):
        with patch.object(m,"confirm",return_value=True), patch.object(m,"ufw_command",return_value="") as ufw:
            m.add_ufw_port(38405,"udp")
        self.assertEqual([c.args for c in ufw.call_args_list],[("allow","38405/udp"),("status","numbered")])

    def test_ufw_deletes_only_selected_number(self):
        listing="Status: active\n[ 1] 22/tcp ALLOW IN Anywhere\n[ 2] 38405/udp (v6) ALLOW IN Anywhere (v6)"
        with patch.object(m,"prompt",return_value="2"), patch.object(m,"confirm",return_value=True), patch.object(
            m,"ufw_command",side_effect=[listing,listing,"Rule deleted",listing]
        ) as ufw:
            m.delete_ufw_port()
        self.assertEqual(ufw.call_args_list[2].args,("--force","delete","2"))

    def test_ufw_bad_rule_number_can_retry_or_return(self):
        listing="Status: active\n[ 1] 22/tcp DENY IN Anywhere\n[ 2] 38405/udp ALLOW IN Anywhere"
        with patch.object(m,"prompt",side_effect=["99","1","0"]), patch.object(
            m,"ufw_command",return_value=listing
        ) as ufw, patch.object(m,"confirm") as confirm:
            m.delete_ufw_port()
        ufw.assert_called_once_with("status","numbered")
        confirm.assert_not_called()

    def test_ufw_refuses_changed_numbered_list(self):
        listing="Status: active\n[ 1] 22/tcp ALLOW IN Anywhere"
        with patch.object(m,"prompt",return_value="1"), patch.object(m,"confirm",return_value=True), patch.object(
            m,"ufw_command",side_effect=[listing,listing.replace("22/tcp","443/tcp")]
        ) as ufw:
            with self.assertRaisesRegex(m.Failure,"列表已变化"):
                m.delete_ufw_port()
        self.assertEqual([c.args for c in ufw.call_args_list],[("status","numbered")]*2)

    def test_ufw_view_has_no_hy2_prompt(self):
        with patch.object(m,"prompt",side_effect=["1","0"]), patch.object(m,"ufw_command",return_value="Status: active") as ufw:
            m.firewall_menu()
        ufw.assert_called_once_with("status","numbered")

    def test_detection(self):
        with patch.object(m.shutil,"which",return_value=True),patch.object(m,"is_active",return_value=True),patch.object(m,"run") as run:
            run.return_value=result("Status: active\n")
            with self.assertRaises(m.Failure):m.firewall_targets()
            run.side_effect=[result("Status: inactive"),result("public\n  interfaces: eth0\nprivate\n")]
            with self.assertRaises(m.Failure):m.firewall_targets()
        with patch.object(m,"run") as run:
            self.assertEqual(m.firewall_targets(),[])
            run.assert_not_called()
