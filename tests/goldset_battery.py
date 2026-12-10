# -*- coding: utf-8 -*-
"""goldset 电池入口（v5.37）：python3 -I tests/goldset_battery.py → 转调 scripts/goldset_check.py"""
import os, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
r = subprocess.run([sys.executable, "-I", "-B",
                    os.path.join(ROOT, "scripts", "goldset_check.py")],
                   env=dict(os.environ, PYTHONIOENCODING="utf-8"))
sys.exit(r.returncode)
