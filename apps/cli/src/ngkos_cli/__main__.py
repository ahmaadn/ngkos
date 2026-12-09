"""Entry point module for running `python -m ngkos_cli`."""

from __future__ import annotations

import sys

from ngkos_cli.cli.main import main

if __name__ == "__main__":
    sys.exit(main())
