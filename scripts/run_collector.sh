
#!/usr/bin/env bash
python -m src.collectors.snscrape_collector --query "$1" --limit "${2:-1000}"
