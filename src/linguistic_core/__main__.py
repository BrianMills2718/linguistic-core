"""Allow `python -m linguistic_core \"<text>\"` to run the multi-event extractor CLI."""

from linguistic_core.multi_event_extractor import main

if __name__ == "__main__":
    raise SystemExit(main())
