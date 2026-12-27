"""Describe target instability after the one model is sealed; no 4o inputs."""
def classify(target, source):
    if target['min_z'] < .5 or target['mean_z'] < .9:
        return 'check_native_label_readout'
    if source['agreement'] - target['agreement'] >= .10:
        return 'inspect_order_effect_by_length_and_turn'
    if target['low_fraction'] - source['low_fraction'] >= .10:
        return 'inspect_margin_support_by_length_and_turn'
    return 'inspect_stable_decisions_and_public_human_vote_disagreement'
