import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import portablemc.cli
from portablemc.standard import StreamRunner

from mcl_launcher import mc_runner


class _Process:
    def __init__(self, code):
        self.returncode = code


@pytest.mark.parametrize("game_code, expected", [(0, 0), (1, 1), (-9, 137), (-15, 143)])
def test_exit_code_of_the_game_is_passed_through(monkeypatch, game_code, expected):
    monkeypatch.setattr(StreamRunner, "process_wait", lambda self, process: None)

    def fake_main(argv):
        StreamRunner.process_wait(None, _Process(game_code))
        sys.exit(0)

    monkeypatch.setattr(portablemc.cli, "main", fake_main)
    with pytest.raises(SystemExit) as result:
        mc_runner.main([])
    assert result.value.code == expected
