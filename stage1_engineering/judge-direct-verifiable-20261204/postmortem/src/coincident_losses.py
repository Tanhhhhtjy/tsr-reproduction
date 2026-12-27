"""Per-half exposure means by program family at the same optimizer step."""
import csv
from collections import defaultdict, Counter
from pathlib import Path
from statistics import mean

root = Path(__file__).resolve().parents[1]
with (root / 'loss-events.csv').open() as handle:
    records = list(csv.DictReader(handle))
programs = [r for r in records if r['kind'] == 'program']
step_family = {r['step']: r['family'] for r in programs}
assert len(programs) == len(step_family) == 768
groups = defaultdict(list)
for r in records:
    half = '1-638' if int(r['step']) <= 638 else '639-1277'
    family = step_family.get(r['step'], 'no-program-event')
    groups[(half, family, r['kind'])].append(float(r['loss']))
with (root / 'coincident-losses.csv').open('w') as handle:
    writer = csv.writer(handle)
    writer.writerow(('optimizer_steps', 'program_family_same_step', 'loss_stream', 'events', 'mean_unweighted_loss'))
    for (half, family, stream), values in sorted(groups.items()):
        writer.writerow((half, family, stream, len(values), mean(values)))
counts = Counter()
for (_, _, stream), values in groups.items():
    counts[stream] += len(values)
assert counts == {'human':5105, 'program':768, 'score':638, 'dialogue':639}
