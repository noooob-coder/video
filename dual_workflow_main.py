"""One-click entrypoint for advanced script + simple workflow."""

import sys

from simple_workflow_main import main as simple_main


if __name__ == "__main__":
    if "--script-source" not in sys.argv[1:]:
        sys.argv.extend(["--script-source", "advanced"])
    simple_main()
