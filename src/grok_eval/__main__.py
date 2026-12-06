"""Allow running via `python -m grok_eval`."""

import sys

from grok_eval.cli import main

if __name__ == "__main__":
    sys.exit(main())
