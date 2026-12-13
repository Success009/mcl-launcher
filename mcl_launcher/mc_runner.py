"""
Runs the PortableMC command line, but exits with the game's own exit code.
PortableMC 4.x exits with 0 even when the game crashed, so crashes could not be detected.
Used as: python mc_runner.py <portablemc arguments>
"""
import collections
import os
import sys

KEEP_LINES = 120


def save_output(lines):
    """Writes the game's last output lines to MCL_GAME_OUTPUT, for crash reports."""
    path = os.environ.get("MCL_GAME_OUTPUT")
    if not path:
        return
    try:
        with open(path, "w", encoding="utf-8", errors="replace") as f:
            f.write("".join(lines))
    except OSError:
        pass


def event_text(event):
    """A game output event is plain text, or a parsed log4j record."""
    if isinstance(event, str):
        return event
    text = "[%s] %s\n" % (getattr(event, "level", ""), getattr(event, "message", event))
    throwable = getattr(event, "throwable", None)
    return text + str(throwable).rstrip() + "\n" if throwable else text


def exit_code_of(returncode):
    """A game killed by a signal has a negative code. Report it the way a shell does."""
    if returncode is None:
        return 0
    return 128 - returncode if returncode < 0 else returncode


def main(argv=None):
    from portablemc.cli import CliRunner, main as portablemc_main
    from portablemc.standard import StreamRunner

    game = {}
    original = StreamRunner.process_wait
    original_event = CliRunner.process_stream_event
    lines = collections.deque(maxlen=KEEP_LINES)

    def process_stream_event(self, event):
        lines.append(event_text(event))
        original_event(self, event)

    def process_wait(self, process):
        try:
            original(self, process)
        finally:
            game["code"] = process.returncode
            save_output(lines)

    StreamRunner.process_wait = process_wait
    CliRunner.process_stream_event = process_stream_event
    try:
        portablemc_main(sys.argv[1:] if argv is None else argv)
    except SystemExit as e:
        if e.code in (None, 0):
            sys.exit(exit_code_of(game.get("code")))
        raise
    finally:
        StreamRunner.process_wait = original
        CliRunner.process_stream_event = original_event


if __name__ == "__main__":
    main()
