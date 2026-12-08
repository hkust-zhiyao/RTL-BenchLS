"""Collect only the declared module, preserving the fixed reference-file context."""

import re


class CollectionError(ValueError):
    pass


def module_spans(text):
    """Match the retained collector's character offsets, ignoring comments/strings."""
    masked = re.sub(r'/\*.*?\*/|//[^\n]*|"(?:\\.|[^"\\])*"',
                    lambda match: ' ' * len(match.group()), text, flags=re.S)
    starts = list(re.finditer(r'\bmodule\s+(?:(?:automatic|static)\s+)?([A-Za-z_][\w$]*)\b', masked))
    ends = list(re.finditer(r'\bendmodule\b', masked))
    if len(starts) != len(ends):
        raise CollectionError('Incomplete module declarations in completion output')
    result = {}
    for start, end in zip(starts, ends):
        if start.end() > end.start() or start[1] in result:
            raise CollectionError('Ambiguous module declarations in completion output')
        result[start[1]] = (start.start(), end.end())
    return result


def collect_target(reference, candidate, top):
    original = module_spans(reference)
    proposed = module_spans(candidate)
    if top not in original or top not in proposed:
        raise CollectionError('Completion output omits the declared target module')
    start, end = original[top]
    first, last = proposed[top]
    return reference[:start] + candidate[first:last] + reference[end:]
