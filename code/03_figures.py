"""Step 3: rebuild the timeline and sensitivity figures from archived records.

The archived fig_cdf.pdf in output/figures is copied to its figure alias.
"""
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

# also expose the figure aliases used in the paper source
import shutil
figs = os.path.join(ROOT, "output", "figures")
for src, dst in (("fig_timeline.pdf", "fig2_timeline.pdf"),
                 ("fig_cdf.pdf", "fig3_cdf.pdf"),
                 ("fig_sensitivity.pdf", "fig4_sensitivity.pdf")):
    sp, dp = os.path.join(figs, src), os.path.join(figs, dst)
    if os.path.isfile(sp) and not os.path.samefile(sp, dp):
        shutil.copyfile(sp, dp)
print("figure aliases written")
