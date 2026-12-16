"""Step 3: rebuild the timeline and sensitivity figures from archived records."""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
for script in ("make_timeline.py", "figures_new.py"):
    print("+", script)
    rc = subprocess.call([sys.executable, os.path.join(HERE, script)], cwd=ROOT)
    if rc != 0:
        sys.exit(rc)
print("figures written")