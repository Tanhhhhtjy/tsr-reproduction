"""Read the immutable selection surface before touching the measurement table."""
from pathlib import Path
from base import *
LOCK="1e9b97408043bcb1f17ffaa5ec32d568c11b5e8ab7ce8253f4fc8dee4a7b3aac"
def opened():
 plan();check(R/'checks/lock.json',LOCK);j=get('checks/lock.json')
 for f,h in j['src'].items():check(R/'src'/f,h)
 for f,h in j['loaded'].items():check(P/f,h)
 check(R/'checks/choices.json',j['hash'])
 return get('checks/choices.json')
def note():
 v=fresh('run/votes');check(F/'run/votes.json',fresh('checks/ballots')['vote_map'])
 return {k:'Y'if x==['Y','Y']else'N'if x==['N','N']else'U'for k,x in v.items()}
