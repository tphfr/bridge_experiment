"""Check the launcher without starting Kit."""

import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import mock_open

import pytest

from scripts import run_isaac


@pytest.mark.parametrize("status", [0, 1])
def test_log_preserves_exit_and_diagnostics(monkeypatch, status):
    stream = mock_open()
    monkeypatch.setattr(Path, "open", stream)
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "mkdir", lambda self, **kwargs: None)
    monkeypatch.setattr(run_isaac, "config", lambda: (Path.cwd(), ""))
    monkeypatch.setattr(
        sys, "argv", ["run_isaac.py", "--log", "run.log", "simulate.py", "--walk"]
    )
    written = bytearray()
    console = SimpleNamespace(
        write=written.extend,
        flush=lambda: None,
    )

    class Proc:
        stdout = (b"first line\n", b"second line\n")

        def wait(self):
            return status

    def launch(cmd, *, cwd, env, stdout, stderr):
        assert "--walk" in cmd and "--log" not in cmd
        assert stderr == subprocess.STDOUT
        assert stdout == subprocess.PIPE
        return Proc()

    monkeypatch.setattr(subprocess, "Popen", launch)
    monkeypatch.setattr(sys, "stdout", SimpleNamespace(buffer=console))
    assert run_isaac.main() == status
    stream.assert_called_once_with("wb")
    handle = stream.return_value
    assert [call.args[0] for call in handle.write.call_args_list] == [
        b"first line\n",
        b"second line\n",
    ]
    assert bytes(written) == b"first line\nsecond line\n"


@pytest.mark.parametrize(
    "options, seconds", [([], "5.0"), (["--segments", "10"], "10.0")]
)
def test_fifty_gui_records_before_replay(monkeypatch, options, seconds):
    monkeypatch.syspath_prepend(str(Path("scripts").resolve()))
    import crowd

    assert crowd.deck_width(10) == 15 and crowd.deck_width(5) == 7.5
    assert crowd.deck_paths(10)[-1] == "/Section_9"
    units, feet = crowd.robot_paths(50)
    assert len(units) == 50 and len(set(feet)) == 100
    assert feet[-2:] == [
        "/Unit_049/left_ankle_roll_link",
        "/Unit_049/right_ankle_roll_link",
    ]
    events = []
    folder = Path("mock-output")
    monkeypatch.setattr(Path, "exists", lambda self: False)
    monkeypatch.setattr(Path, "mkdir", lambda self, **kwargs: None)
    monkeypatch.setattr(
        sys,
        "argv",
        ["crowd.py", "--robots", "50", *options, "--gui", "--out", str(folder)],
    )

    def record(cmd, *, check):
        assert cmd[cmd.index("--robots") + 1] == "50"
        assert cmd[cmd.index("--seconds") + 1] == seconds
        assert cmd[cmd.index("--segments") + 1] == ("10" if options else "5")
        assert cmd[cmd.index("--out") + 1] == str(folder)
        assert "--record" in cmd and "--gui" not in cmd
        events.append("record")
        return SimpleNamespace(returncode=0)

    monkeypatch.setattr(subprocess, "run", record)
    app = SimpleNamespace(close=lambda exit_code: events.append(exit_code))
    monkeypatch.setattr(crowd, "start", lambda gui: app if gui else None)
    monkeypatch.setattr(
        crowd, "replay", lambda out, viewer: events.append((out, viewer))
    )
    assert crowd.main() == 0
    assert events == ["record", (folder, app), 0]
