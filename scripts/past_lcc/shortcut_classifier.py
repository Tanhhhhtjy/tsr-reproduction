"""Paired linear probes. Mirrored training rows share a fold, test pairs count once."""
from .analyze_style import STYLE


def probe(pairs, seed):
    import numpy as np
    from sklearn.linear_model import LogisticRegression
    from sklearn.model_selection import GroupKFold
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    ids = [p["prompt_id"] for p in pairs]
    n = len(set(ids))
    result = dict(n=len(ids), prompts=n, random=0.5)
    if n < 5:
        return dict(result, skipped="fewer_than_five_distinct_prompts")
    length = ("chars", "tokens") if pairs[0]["token_gap"] is not None else ("chars",)
    splits = list(GroupKFold(n_splits=5, shuffle=True, random_state=seed).split(ids, groups=ids))
    for kind, names in [("length", length), ("style", STYLE), ("both", length + STYLE)]:
        diff = np.asarray([[p["chosen"][k] - p["rejected"][k] for k in names]
                           for p in pairs], dtype=float)
        points = np.empty(len(ids))
        folds = []
        for train, test in splits:
            # Both orientations make label order uninformative; a zero margin earns half.
            x = diff[train]
            fit = make_pipeline(StandardScaler(with_mean=False),
                                LogisticRegression(fit_intercept=False, max_iter=500))
            fit.fit(np.vstack([x, -x]), np.repeat([1, 0], len(x)))
            margin = fit.decision_function(diff[test])
            points[test] = (np.sign(margin) + 1) / 2
            folds.append(float(points[test].mean()))
        result[kind] = dict(accuracy=float(points.mean()), folds=folds,
                            ties=int((points == .5).sum()), features=list(names))
    return result


def classify(pairs, seed):
    return dict(all_pairs=probe(pairs, seed),
                within_100_chars=probe([p for p in pairs if abs(p["char_gap"]) <= 100], seed))
