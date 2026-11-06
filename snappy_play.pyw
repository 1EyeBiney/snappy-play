"""Snappy Play launcher.

Usage: pythonw snappy_play.pyw [file or folder ...]

If Snappy Play is already running, the files are handed to it and this
process exits straight away.
"""
import logging
import os
import sys


def _setup_logging():
    # Run without a console, so errors go to a log file instead of vanishing.
    folder = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "Snappy Play")
    os.makedirs(folder, exist_ok=True)
    logging.basicConfig(
        filename=os.path.join(folder, "error.log"),
        level=logging.WARNING,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )


def run():
    _setup_logging()
    try:
        paths = [os.path.abspath(p) for p in sys.argv[1:]]

        from snappy import handoff
        if not handoff.is_first_instance():
            if not handoff.send_to_running(paths):
                logging.error("could not reach the running Snappy Play to open %r", paths)
            return

        from snappy.window import main
        main(paths)
    except Exception:
        logging.exception("Snappy Play stopped with an error")
        raise


if __name__ == "__main__":
    run()
