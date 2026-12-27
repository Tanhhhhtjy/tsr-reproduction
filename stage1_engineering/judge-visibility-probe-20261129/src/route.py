"""Frozen routing; inputs are flags computed from the definitions in protocol-draft.json."""
def select_layout(m):
    # Choose using the closed tasks only, before reading any open preference outcomes.
    if m['T_over_S'] and m['Q_pass'] and m['T_content']:
        return 'T'
    if m['J_over_S'] and m['J_content']:
        return 'J'
    if m['S_content']:
        return 'S'
    return None

def individual(m):
    layout=select_layout(m)
    if m['direct_usable']:
        return 'DIRECT'
    if layout is None:
        if m['content_instrument_failure']:return 'INVALID'
        if m['Q_and_S_clear_failure_same_family']:return 'NARROW_FAILURE'
        return 'INCONCLUSIVE'
    if not m['direct_score_valid'] or not m['selected_score_valid']:
        return 'INVALID_SCORE'
    if m['selected_competent'] and m['open_clear'] and m['closed_gain_over_direct']:
        return 'CHECKED'
    if m['open_harm']:return 'OPEN_HARM'
    if layout!='J' and m['Q_pass'] and m['residual_units']>=4 and m['both_rank_fail'] and m['open_clear']:
        return 'MAPPING_REVIEW'
    return 'INCONCLUSIVE'

def route(b,q,q_advantage,global_block=False):
    if global_block:return 'RETURN_INCOMPLETE'
    if b=='DIRECT':return 'B0_DIRECT_TRANSFER_REVIEW'
    if b=='CHECKED':return 'B0_SELECTED_LAYOUT_TRANSFER_REVIEW'
    if q in ('DIRECT','CHECKED'):
        if b in ('INVALID','INVALID_SCORE'):return 'REVIEW_B0_INSTRUMENT_ONLY'
        if b in ('NARROW_FAILURE','OPEN_HARM','MAPPING_REVIEW','INCONCLUSIVE') and q_advantage:return 'QWEN_MATCHED_BASELINE_REVIEW'
        return 'CLOSE_AS_INCONCLUSIVE'
    if b=='MAPPING_REVIEW':return 'B0_SCORE_MAPPING_DESIGN_REVIEW'
    if b in ('INVALID','INVALID_SCORE') or q in ('INVALID','INVALID_SCORE'):return 'REVIEW_FAILED_INSTRUMENT_ONLY'
    if b=='OPEN_HARM':return 'SHELVE_B0_CHECKED_TRANSFER'
    if b=='NARROW_FAILURE' and q=='NARROW_FAILURE':return 'CLOSE_THIS_ZERO_SHOT_RECIPE'
    return 'CLOSE_AS_INCONCLUSIVE'
