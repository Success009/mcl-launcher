import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcl_launcher import restart_watch as rw


def test_no_flag_means_one_run(tmp_path):
    flag = str(tmp_path / "f.flag")
    calls = []
    assert rw.run_with_restart(["g"], {}, flag, runner=lambda c, env: calls.append(c)) == 1
    assert len(calls) == 1


def test_flag_written_by_game_restarts_once(tmp_path):
    flag = str(tmp_path / "f.flag")
    calls = []

    def runner(cmd, env):
        calls.append(cmd)
        if len(calls) == 1:
            open(flag, "w").write("restart\n")

    assert rw.run_with_restart(["g"], {}, flag, runner=runner) == 2
    assert not os.path.exists(flag)


def test_stale_flag_is_ignored(tmp_path):
    flag = str(tmp_path / "f.flag")
    open(flag, "w").write("old\n")
    calls = []
    assert rw.run_with_restart(["g"], {}, flag, runner=lambda c, env: calls.append(c)) == 1


def test_restart_loop_is_capped(tmp_path):
    flag = str(tmp_path / "f.flag")

    def runner(cmd, env):
        open(flag, "w").write("restart\n")

    assert rw.run_with_restart(["g"], {}, flag, runner=runner, max_restarts=3) == 4


def test_watcher_command_carries_the_game_command(tmp_path):
    cmd = ["python", "-m", "portablemc", "start", "fabric:26.3"]
    w = rw.watcher_command(cmd, "x.flag")
    assert w[1].endswith("restart_watch.py")
    assert w[2] == "x.flag"
    assert json.loads(w[3]) == cmd


def test_detach_options_match_the_os():
    k = rw.detach_kwargs()
    if os.name == "nt":
        assert "creationflags" in k
    else:
        assert k == {"start_new_session": True}
