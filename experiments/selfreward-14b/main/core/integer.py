"""Validate explicit local self-judge scores without treating parse failures as zero."""
import collections
import math
import re

PARSER = 'explicit-score-v1'
LABEL = re.compile(r'\bScore:\s*([^\s]+)', re.IGNORECASE)
NUMBER = re.compile(r'[+-]?(?:\d+(?:\.\d*)?|\.\d+)')


def extract_score(judgments):
    # One judgment per response. Missing,
    # duplicated, conflicting and out-of-range score labels are invalid.
    if not isinstance(judgments, list) or len(judgments) != 1 or not isinstance(judgments[0], str):
        return None, 'invalid_judgment_count_or_type'
    matches = LABEL.findall(judgments[0])
    if not matches:
        return None, 'missing_score'
    if len(matches) != 1:
        return None, 'multiple_score_labels'
    token = matches[0].strip('`*').rstrip('.,;')
    if not NUMBER.fullmatch(token):
        return None, 'malformed_score'
    value = float(token)
    if not math.isfinite(value) or not 0 <= value <= 5:
        return None, 'out_of_range_score'
    return value, None


def parse(x, stop):
    if stop != 'EOS':
        return (None, 'capped')
    (val, why) = extract_score([x])
    if val is None:
        return (None, why)
    if not val.is_integer():
        return (None, 'fractional')
    if val == 0:
        return (None, 'zero')
    return (int(val), None)
