"""One-click entrypoint for advanced script + simple workflow."""

import sys

from simple_workflow_main import main as simple_main


if __name__ == "__main__":
    if "--script-source" not in sys.argv[1:]:
        sys.argv.extend(["--script-source", "advanced"])
    if "--advanced-script-fallback" not in sys.argv[1:]:
        sys.argv.extend(["--advanced-script-fallback", "none"])
    simple_main()
