"""Step 2: aggregate results.json into summary.json and paired tables."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for script in ("analysis.py", "make_paired_table.py"):
    print("+", script)
    rc = subprocess.call([sys.executable, os.path.join(HERE, script)])
    if rc != 0:
        sys.exit(rc)
