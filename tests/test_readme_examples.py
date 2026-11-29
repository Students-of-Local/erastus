"""Every `erastus` command in README.md runs and returns no error."""

import json
import re
import shlex
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_readme_commands_run(tmp_path):
    cmds = re.findall(r"^\.venv/bin/erastus (.+?)(?:\s+#.*)?$", (ROOT / "README.md").read_text(), re.M)
    assert len(cmds) >= 5
    env = {"ERASTUS_HOME": str(tmp_path), "PYTHONPATH": str(ROOT / "src"), "PATH": "/usr/bin:/bin"}
    for c in cmds:
        out = subprocess.run([sys.executable, "-m", "erastus.cli", *shlex.split(c)], cwd=ROOT, env=env, capture_output=True, text=True)
        assert out.returncode == 0, (c, out.stderr)
        if out.stdout.lstrip().startswith("{"):
            assert "error" not in json.loads(out.stdout), (c, out.stdout[:300])


def test_example_facts_match_seed_expected():
    case = json.loads((ROOT / "evals/harness/seed/seed-single-diner.json").read_text())
    assert json.loads((ROOT / "examples/facts-single.json").read_text()) == case["facts"]
