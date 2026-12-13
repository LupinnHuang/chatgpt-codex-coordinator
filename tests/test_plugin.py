import json
import runpy
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from xml.etree import ElementTree


ROOT = Path(__file__).resolve().parents[1]
builder = runpy.run_path(str(ROOT / "tools/build_plugin.py"))
SKILL = "skills/project-coordinator/"


class PluginTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.stage = Path(folder.name) / "插件 包"
        self.portable, self.local = builder["build"](self.stage)

    def test_single_plugin_root_and_matching_local_install(self):
        with zipfile.ZipFile(self.portable) as plugin, zipfile.ZipFile(self.local) as kit:
            self.assertIsNone(plugin.testzip())
            self.assertIsNone(kit.testzip())
            self.assertEqual(plugin.namelist().count("plugin.json"), 1)
            self.assertIn(SKILL + "SKILL.md", plugin.namelist())
            self.assertEqual([p for p in plugin.namelist() if p.endswith("SKILL.md")], [SKILL + "SKILL.md"])
            manifest = json.loads(plugin.read("plugin.json"))
            market = json.loads(kit.read(".agents/plugins/marketplace.json"))
            entry, = market["plugins"]
            self.assertEqual(entry["name"], manifest["name"])
            self.assertEqual(entry["source"]["path"], "./plugins/" + manifest["name"])
            prefix = entry["source"]["path"][2:] + "/"
            self.assertIn((manifest["name"] + "@" + market["name"]).encode(), kit.read("INSTALL.md"))
            for name in plugin.namelist():
                self.assertEqual(plugin.read(name), kit.read(prefix + name))
                self.assertNotIn("..", Path(name).parts)
                self.assertFalse(Path(name).is_absolute())
                self.assertTrue(name.startswith((SKILL, "assets/")) or name in {"plugin.json", "LICENSE"})
            self.assertEqual(len(kit.namelist()), len(plugin.namelist()) + 2)

    def test_interface_and_qualified_starter(self):
        with zipfile.ZipFile(self.portable) as plugin:
            manifest = json.loads(plugin.read("plugin.json"))
            ui = manifest["extensions"]["com.openai"]["interface"]
            self.assertTrue(all(0 < len(ui[k]) <= 30 for k in ("displayName", "shortDescription")))
            self.assertTrue(1 <= len(ui["defaultPrompt"]) <= 3)
            self.assertTrue(all(0 < len(prompt) <= 128 for prompt in ui["defaultPrompt"]))
            self.assertEqual(len(ui["defaultPrompt"]), len(set(ui["defaultPrompt"])))
            for key in ("composerIcon", "logo"):
                icon = ElementTree.fromstring(plugin.read(ui[key].removeprefix("./")))
                self.assertEqual(icon.get("height"), icon.get("width"))
                self.assertGreaterEqual(int(icon.get("width")), 48)
            agent = SKILL + "agents/openai.yaml"
            self.assertIn(f"${manifest['name']}:project-coordinator".encode(), plugin.read(agent))
            self.assertIn(b"$project-coordinator", (ROOT / agent).read_bytes())

    def test_unpacked_checker_works_without_repo_or_dependencies(self):
        with zipfile.ZipFile(self.portable) as plugin:
            plugin.extractall(self.stage / "unpacked")
        skill = self.stage / "unpacked" / SKILL
        command = [sys.executable, "-I", "-S", "-X", "utf8", "scripts/check_board.py",
                   "references/board-example.json", "--order", "A4"]
        run = subprocess.run(command, cwd=skill, capture_output=True, check=True)
        draft = json.loads(run.stdout)
        self.assertEqual(draft["inputs"], {"B1": 1})
        self.assertNotIn("evidence", draft)
        self.assertNotIn("binding", draft)
        self.assertIn("待复核", draft["materials"]["B1"])

    def test_rerun_is_reproducible(self):
        again = builder["build"](self.stage / "repeated")
        for original, second in zip((self.portable, self.local), again):
            self.assertEqual(original.read_bytes(), second.read_bytes())

    def test_private_files_do_not_enter_packages(self):
        private = self.stage / "source"
        for name in builder["MEMBERS"]:
            path = private / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes((ROOT / name).read_bytes())
        for name in (".coordination/board.json", SKILL + "references/customer-notes.md",
                     ".git/config", SKILL + "scripts/__pycache__/local.pyc"):
            path = private / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"excluded")
        manifest, files = builder["plugin_files"](private)
        self.assertNotIn(b"excluded", files.values())
        self.assertNotIn(b"excluded", builder["local_files"](manifest, files).values())
        (private / SKILL / "SKILL.md").unlink()
        with self.assertRaises(FileNotFoundError):
            builder["plugin_files"](private)
