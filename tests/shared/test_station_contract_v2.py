"""Kiểm bộ phân giải trạm của plugin qua lệnh công khai ở cả hai chế độ."""

import hashlib
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pytest

ROOT = Path(__file__).resolve().parents[2]
RESOLVER = Path("scripts/station_resolve.py")
MANIFEST = Path("workspace.station.json")
STATION_ENV = "WS_AGENT_WRITING_STUDIO"
ROOT_ENV = "OPCOS_ROOT"
LEGACY = {"VIDEO_STATION", "VOICE_STATION", "ADS_DATA", "MARKETING_STUDIO_DATA", "WRITING_STUDIO_DATA"}
TEMPLATE_SHA256 = "10c4f71358dcaaba2dc142847fbcf86d085f7771c98a69d5d7689aa3ff6ff91d"


class TestStationContractV2(unittest.TestCase):
    @pytest.fixture(autouse=True)
    def use_tmp_path(self, tmp_path):
        self.tmp = tmp_path

    def setUp(self):
        if not hasattr(self, "tmp"):
            temp = tempfile.TemporaryDirectory()
            self.addCleanup(temp.cleanup)
            self.tmp = Path(temp.name).resolve()
        self.repo = self.tmp / "plugin"
        (self.repo / RESOLVER.parent).mkdir(parents=True)
        (self.repo / ".git").mkdir()
        shutil.copyfile(ROOT / MANIFEST, self.repo / MANIFEST)
        shutil.copyfile(ROOT / RESOLVER, self.repo / RESOLVER)
        self.env = {key: value for key, value in os.environ.items()
                    if key not in LEGACY and not key.startswith((ROOT_ENV.removesuffix("ROOT"), "WS_"))}
        self.env["PYTHONIOENCODING"] = "utf-8"

    def run_resolver(self, *args):
        return subprocess.run(
            [sys.executable, "-B", str(self.repo / RESOLVER), *args],
            cwd=self.repo, env=self.env, capture_output=True, encoding="utf-8", timeout=30,
        )

    def assert_path(self, result, expected):
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(expected.is_absolute())
        self.assertEqual(result.stdout.splitlines(), [str(expected)])

    def shared_station(self):
        system_root = self.tmp / "system-root"
        workspaces = system_root / "workspaces"
        registry = system_root / "system/registry"
        resolver = system_root / "system/operations/lib/ws_resolve.py"
        registry.mkdir(parents=True)
        resolver.parent.mkdir(parents=True)
        (registry / "workspaces.json").write_text(
            json.dumps({"station_areas": {"agent-writing-studio": "writing"}}), encoding="utf-8",
        )
        resolver.write_text(
            """import json
import os
import sys
from pathlib import Path

command, repo, *args = sys.argv[1:]
with Path(__file__).with_suffix(".calls").open("a", encoding="utf-8") as calls:
    calls.write(command + "\\n")
registry = Path(os.environ["OPCOS_ROOT"]) / "system/registry/workspaces.json"
area = json.loads(registry.read_text(encoding="utf-8"))["station_areas"][repo]
assert args[-2] == "--manifest"
manifest = json.loads(Path(args[-1]).read_text(encoding="utf-8"))
assert (manifest["repo_key"], manifest["area_id"], manifest["version"]) == (repo, area, 2)
base = Path(os.environ["OPCOS_WORKSPACES"]) / "_STUDIOS" / repo
if command == "station":
    assert len(args) == 2
    print(base)
else:
    assert command == "slot" and args[1] == "--path-only"
    print(base / manifest["slots"][args[0]])
""", encoding="utf-8",
        )
        self.env.update(OPCOS_ROOT=str(system_root), OPCOS_WORKSPACES=str(workspaces))
        return workspaces / "_STUDIOS/agent-writing-studio", resolver.with_suffix(".calls")

    def test_integrated(self):
        root, _ = self.shared_station()
        self.assert_path(self.run_resolver("root"), root)
        self.assert_path(self.run_resolver("slot", "work", "--ensure"), root / "work")
        self.assertTrue((root / "work").is_dir())

    def test_in_process_station_process_count(self):
        shared, calls_file = self.shared_station()
        spec = importlib.util.spec_from_file_location("writing_station", ROOT / "shared/scripts/station.py")
        station = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(station)
        station.RESOLVER = self.repo / RESOLVER
        self.env.update(HOME=str(self.tmp), USERPROFILE=str(self.tmp),
                        OPCOS_ROOT="~/system-root", OPCOS_WORKSPACES="~/system-root/workspaces")
        for slot in (False, True):
            for source, root in ((station.CLI, self.tmp / "trạm"), (ROOT_ENV, shared)):
                delegated = [] if source == station.CLI else ["slot"] if slot else ["station"]
                with self.subTest(slot=slot, source=source):
                    self.check_process_count(station, slot, source, root, calls_file, delegated)

    def check_process_count(self, station, slot, source, root, calls_file, delegated):
        calls_file.unlink(missing_ok=True)
        env = dict(self.env)
        if slot and source == station.CLI:
            env[STATION_ENV] = str(root)
        with (mock.patch.object(os, "environ", env),
              mock.patch.object(subprocess, "run", wraps=subprocess.run) as run,
              mock.patch.object(subprocess, "Popen", wraps=subprocess.Popen) as popen):
            if slot:
                self.assertEqual(station.resolve_slot("work"), root / "work")
            else:
                explicit = str(root) if source == station.CLI else None
                self.assertEqual(station.resolve_station(explicit)[1], root)
            self.assertEqual(env[ROOT_ENV], "~/system-root")
            self.assertEqual(env["OPCOS_WORKSPACES"], "~/system-root/workspaces")
        calls = calls_file.read_text(encoding="utf-8").splitlines() if calls_file.exists() else []
        self.assertEqual(calls, delegated)
        self.assertEqual(run.call_count, popen.call_count)
        # Count delegated calls hidden inside the old wrapper process as well.
        direct_delegates = sum(Path(call.args[0][1]).name == "ws_resolve.py"
                               for call in run.call_args_list)
        self.assertEqual(popen.call_count + len(calls) - direct_delegates, len(delegated))

    def test_standalone(self):
        root = self.repo / "workspaces"
        self.assert_path(self.run_resolver("root"), root)
        self.assert_path(self.run_resolver("slot", "exports", "--ensure"), root / "out")
        self.assertTrue((root / "out").is_dir())

    def test_station_env_changes_destination(self):
        target = self.tmp / "xưởng thử"
        (target / "out").mkdir(parents=True)
        self.env[STATION_ENV] = str(target)
        self.assert_path(self.run_resolver("slot", "exports"), target / "out")

    def assert_bad_manifest(self, update=None, *, remove=None):
        manifest = self.repo / MANIFEST
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if remove:
            data.pop(remove, None)
        if update:
            data.update(update)
        manifest.write_text(json.dumps(data), encoding="utf-8")
        result = self.run_resolver("slot", "work", "--ensure")
        self.assertEqual(result.returncode, 2, result.stderr)
        self.assertEqual(result.stdout, "")
        self.assertIn("WS_BAD_MANIFEST", result.stderr)
        self.assertFalse((self.repo / "workspaces").exists())

    def test_missing_slots(self):
        self.assert_bad_manifest(remove="slots")

    def test_invalid_slot_path(self):
        for invalid in (self.tmp.as_posix(), "../outside"):
            with self.subTest(path=invalid):
                self.assert_bad_manifest({"slots": {"work": invalid}})

    def test_version_three(self):
        self.assert_bad_manifest({"version": 3})

    def test_unknown_key(self):
        self.assert_bad_manifest({"unexpected": True})

    def test_wrong_station_env(self):
        self.assert_bad_manifest({"station_env": "WS_OTHER_STUDIO"})

    def test_template_sha256(self):
        content = (ROOT / RESOLVER).read_bytes()
        self.assertEqual(
            hashlib.sha256(content.replace(b"\r\n", b"\n")).hexdigest(), TEMPLATE_SHA256,
        )
