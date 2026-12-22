import importlib.util
import shutil
import tempfile
import unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location("pm",Path(__file__).parents[1]/"v2"/"engine.py")
pm=importlib.util.module_from_spec(spec);spec.loader.exec_module(pm)
class Tests(unittest.TestCase):
    def test_new_and_redeploy(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);p=root/"AGENTS.md";p.write_text("# 自定义规则\n保留",encoding="utf-8")
            self.assertEqual(pm.deploy(root)["selfcheck"]["integrity"],"ok")
            first=p.read_text(encoding="utf-8")
            self.assertTrue(first.startswith(pm.START))
            self.assertLess(first.index(pm.END),first.index("# 自定义规则"))
            pm.deploy(root)
            second=p.read_text(encoding="utf-8")
            self.assertEqual(first,second)
            self.assertIn("保留",second)
            self.assertEqual(second.count(pm.START),1)
            self.assertFalse((root/".git").exists())
            self.assertIn(".project-memory", (root/"打开记忆页面.cmd").read_text(encoding="utf-8"))
    def test_entry_top_with_frontmatter_and_bottom_migration(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td)
            p=root/"AGENTS.md"
            p.write_text("---\ntrigger: always_on\n---\n\n# 业务规则\n内容\n\n"+pm.START+"\n旧入口\n"+pm.END+"\n",encoding="utf-8")
            pm.deploy(root)
            text=p.read_text(encoding="utf-8")
            self.assertTrue(text.startswith("---\ntrigger: always_on\n---\n\n"+pm.START))
            self.assertLess(text.index(pm.END),text.index("# 业务规则"))
            self.assertEqual(text.count(pm.START),1)
            self.assertIn("context --task",text)
            self.assertIn("MEMORY_RULES.md",text)
            pm.deploy(root)
            self.assertEqual(text,p.read_text(encoding="utf-8"))
    def test_legacy(self):
        with tempfile.TemporaryDirectory() as td:
            root=Path(td);shutil.copytree(Path(__file__).parent/"fixtures"/"complete"/"memory",root/"memory")
            raw=(root/"memory"/"decisions.md").read_bytes()
            p=root/"AGENTS.md";p.write_text(pm.LEGACY.replace("MEMORY_RULES.md",chr(96)+"MEMORY_RULES.md"+chr(96)).replace("memory/",chr(96)+"memory/"+chr(96)),encoding="utf-8")
            self.assertGreaterEqual(pm.deploy(root)["migration"]["files"],4)
            self.assertEqual(raw,(root/"memory"/"decisions.md").read_bytes())
            self.assertNotIn("读取和维护",p.read_text(encoding="utf-8"))
            c=pm.connect(root)
            try:
                self.assertEqual(pm.context(c)["revision"],1)
                self.assertTrue(pm.search(c,"独立"))
                self.assertTrue(pm.search(c,"浏览器",status="pending"))
                self.assertEqual(pm.migrate(c,root)["files"],0)
            finally:c.close()
    def test_conflict_and_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            c=pm.connect(Path(td))
            try:
                n={"tier":1,"type":"rule","topic":"customer.count","content":"客户去重","status":"active"}
                pm.save(c,{"expected_revision":0,"handoff":{"goal":"分析"},"memories":[n]})
                with self.assertRaises(ValueError):pm.save(c,{"expected_revision":0,"handoff":{"goal":"冲突"}})
                self.assertEqual(pm.save(c,{"memories":[{**n,"content":"按门店去重"}]})["notes"][0]["status"],"pending")
                old=pm.search(c,"去重")[0]
                pm.manage(c,{"id":old["id"],"expected_updated":old["updated"],"pinned":True})
                with self.assertRaises(ValueError):pm.save(c,{"memories":[{**n,"content":"取代","supersedes_id":old["id"]}]})
                with self.assertRaises(ValueError):pm.save(c,{"expected_revision":1,"handoff":{"goal":"回滚"},"memories":[{**n,"content":"password: secret123"}]})
                self.assertEqual(pm.current(c)[0],1)
            finally:c.close()
if __name__=="__main__":unittest.main()
