#!/bin/bash
set -euo pipefail

python3 -c 'from pathlib import Path; Path("/app/answer.txt").write_text("\u00b0C", encoding="utf-8")'
