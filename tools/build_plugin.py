"""Build the portable plugin and a separate Codex local-marketplace kit."""

import argparse
import json
import os
import re
import stat
import tempfile
import zipfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MARKET = "lupinn-tools"
SKILL = "skills/project-coordinator/"
# Keep local boards, developer files and caches out of both packages by construction.
MEMBERS = (
    "plugin.json",
    "LICENSE",
    "assets/coordinator.svg",
    SKILL + "SKILL.md",
    SKILL + "LICENSE",
    SKILL + "agents/openai.yaml",
    SKILL + "references/board-example.json",
    SKILL + "references/board.md",
    SKILL + "references/chat-tools.md",
    SKILL + "references/routing.md",
    SKILL + "scripts/check_board.py",
)


def regular_file(root, name):
    path = root
    for part in Path(name).parts:
        path = path / part
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError(f"Refusing to package a linked path: {name}")
    if not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a regular file: {name}")
    return path.read_bytes()


def plugin_files(root=ROOT):
    files = {name: regular_file(root, name) for name in MEMBERS}
    manifest = json.loads(files["plugin.json"])
    if manifest["name"] != "chat-coordinator" or not re.fullmatch(r"\d+\.\d+\.\d+", manifest["version"]):
        raise ValueError("Expected chat-coordinator with a numeric major.minor.patch version")
    ui = manifest["extensions"]["com.openai"]["interface"]
    for field in ("composerIcon", "logo"):
        if ui[field] not in {"./" + key for key in files if key.startswith("assets/")}:
            raise ValueError(f"Missing asset for {field}")
    # Codex qualifies the installed skill name. Keep the standalone starter intact.
    agent = SKILL + "agents/openai.yaml"
    short = b"$project-coordinator"
    if files[agent].count(short) != 1:
        raise ValueError("Expected one standalone skill mention in agents/openai.yaml")
    files[agent] = files[agent].replace(short, f"${manifest['name']}:project-coordinator".encode())
    return manifest, files


def local_files(manifest, files):
    name = manifest["name"]
    folder = f"plugins/{name}"
    catalog = {
        "name": MARKET,
        "interface": {"displayName": "LupinnHuang · 对话统筹"},
        "plugins": [{
            "name": name,
            "source": {"source": "local", "path": "./" + folder},
            "policy": {"installation": "AVAILABLE", "authentication": "ON_INSTALL"},
            "category": "Productivity",
        }],
    }
    kit = {f"{folder}/{key}": content for key, content in files.items()}
    kit[".agents/plugins/marketplace.json"] = (json.dumps(catalog, ensure_ascii=False, indent=2) + "\n").encode()
    kit["INSTALL.md"] = regular_file(ROOT, "tools/INSTALL.md")
    return kit


def write_archive(target, files):
    # Fixed timestamps and ordering make builds from unchanged input reproducible.
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as tmp:
        staged = Path(tmp) / target.name
        with zipfile.ZipFile(staged, "w") as archive:
            for name in sorted(files):
                entry = zipfile.ZipInfo(name)
                entry.create_system = 3
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                archive.writestr(entry, files[name], compress_type=zipfile.ZIP_DEFLATED)
        with zipfile.ZipFile(staged) as archive:
            if archive.namelist() != sorted(files) or any(archive.read(k) != v for k, v in files.items()):
                raise ValueError(f"Archive verification failed: {target}")
        os.replace(staged, target)


def build(out):
    manifest, files = plugin_files()
    kit = local_files(manifest, files)
    name, version = manifest["name"], manifest["version"]
    portable = out / f"{name}-{version}.zip"
    local = out / f"{name}-local-{version}.zip"
    write_archive(portable, files)
    write_archive(local, kit)
    return portable, local


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=ROOT / "dist")
    for path in build(parser.parse_args().out):
        print(path)
