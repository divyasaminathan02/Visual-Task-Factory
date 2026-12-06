#!/bin/bash
set -euo pipefail

python3 -c 'from pathlib import Path; Path("/app/answer.txt").write_text("danger", encoding="utf-8")'
