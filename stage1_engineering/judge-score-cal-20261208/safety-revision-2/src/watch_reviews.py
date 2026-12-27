"""Track CPU review work independently of the controlling pane. Never creates votes or fills missing IDs."""
from common import *
from review_coverage import status
from progress import update
import fcntl,time,subprocess
def run():
    with (OUT/'private/reviewer-monitor.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        while True:
            s=status();update()
            if all((OUT/'votes'/f'r1-{k}.json').exists() for k in 'ab'):
                full=True
                from review_io import load_votes,join
                try:
                    for k in 'ab':load_votes('r1',k)
                except (AssertionError,ValueError):full=False
                if full:
                    join('r1')
                    if (OUT/'rounds/r1/decisions.json').exists():break
            time.sleep(20)
if __name__=='__main__':run()
