#!/bin/bash
set -euo pipefail

python3 -c 'from pathlib import Path; Path("/app/answer.txt").write_text("CORE COOLANT TEMP", encoding="utf-8")'
