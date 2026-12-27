"""Run engineer-owned replay programs in isolated mode, outside input directories."""
from pathlib import Path
import runpy
import sys
if not sys.flags.isolated:raise RuntimeError('python -I required')
parent=Path(__file__).resolve().parents[2]
entry=sys.argv[1]
if entry not in ('replay','j1','blind','test_stage1'):raise ValueError('unknown entry')
sys.path.insert(0,str(parent))
sys.argv=[str(parent/(entry+'.py')),*sys.argv[2:]]
runpy.run_path(sys.argv[0],run_name='__main__')
