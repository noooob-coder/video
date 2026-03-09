"""Root-level entrypoint for revising one shot in a simple workflow run."""

from scripts.revise_simple_workflow_shot import main as revise_shot_main


if __name__ == "__main__":
    raise SystemExit(revise_shot_main())
