#!/usr/bin/env python3
"""RunTrail: compare a recorded test run with today's workspaces."""
import sys
sys.dont_write_bytecode = True
from rt.cli import main

if __name__ == "__main__":
    raise SystemExit(main())
