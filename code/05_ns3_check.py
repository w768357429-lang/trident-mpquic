"""Step 5 (optional): analyse ns-3 trace files produced by ns3/trident_rtt.cc.

Put the ns-3 JSON output in data/processed/ns3_rtt_main48.json first
(see ns3/README.md); this script prints the summary used in Section 5.1.
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
src = os.path.join(ROOT, "data", "processed", "ns3_rtt_main48.json")
if not os.path.isfile(src):
    print("missing", src)
    print("run ns3/trident_rtt.cc first (see ns3/README.md) and copy the JSON here")
    sys.exit(1)
sys.exit(subprocess.call([sys.executable, os.path.join(HERE, "analyze_ns3.py"), src]))
