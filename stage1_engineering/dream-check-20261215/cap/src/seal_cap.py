from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parent))
from common_d import *
import screen
# Run this file against the cap tree only after all final receipts have been returned.
if __name__=='__main__':
 p=R
 veto,dec=screen.marks('review')
 screen.write(p/'private/results.json',dict(veto=veto,marks=dec))
 print('Supplement votes on',len(dec),'slots verified')
