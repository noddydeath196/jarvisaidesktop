"""Frozen-backend entry script used by PyInstaller."""

import multiprocessing

from jarvis.__main__ import main

if __name__ == "__main__":
    multiprocessing.freeze_support()
    main()
