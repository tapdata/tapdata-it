"""Independent DM TIME(6) to UTC clock oracle for Doris string columns."""
import re
from datetime import datetime, timedelta


def expected(value, offset):
    if value is None:
        return None
    offset = offset or '+00:00'
    if not re.fullmatch(r'[+-](?:0\d|1\d|2[0-3]):[0-5]\d', offset):
        raise ValueError('invalid offset')
    if not re.fullmatch(r'\d\d:\d\d:\d\d\.\d{6}', value):
        raise ValueError('expected TIME(6)')
    local = datetime.strptime(value, '%H:%M:%S.%f')
    shift = timedelta(hours=int(offset[1:3]), minutes=int(offset[4:]))
    return (local - shift if offset[0] == '+' else local + shift).strftime('%H:%M:%S.%f')


def compare(source, target, timezone):
    """Rows: (id, LT, ZL clock, ZL offset) and (id, LT, ZL). Return (key, field) pairs, using row for missing keys."""
    def index(rows):
        result = {}
        for key, *fields in rows:
            if key in result:
                raise ValueError('duplicate key')
            result[key] = fields
        if not result:
            raise ValueError('empty snapshot')
        return result

    left, right = index(source), index(target)
    errors = [(key, 'row') for key in left.keys() ^ right.keys()]
    for key in left.keys() & right.keys():
        source_lt, source_zl, zl_offset = left[key]
        if source_zl is not None and not zl_offset:
            raise ValueError('missing explicit offset')
        lt, zl = right[key]
        if expected(source_lt, timezone) != lt:
            errors.append((key, 'LT'))
        if expected(source_zl, zl_offset) != zl:
            errors.append((key, 'ZL'))
    return sorted(errors)


def diagnose(source, layers, timezone):
    """First observed mismatch on independent UTC projections for one event."""
    first = {}
    for layer in ('source_event', 'pdk', 'engine', 'binding', 'readback'):
        for key, field in compare(source, layers[layer], timezone):
            first.setdefault((key, field), layer)
    return sorted((key, field, layer) for (key, field), layer in first.items())


if __name__ == '__main__':
    import json
    import sys

    snapshot = json.load(sys.stdin)
    differences = compare(snapshot['source'], snapshot['target'], snapshot['timezone'])
    print(json.dumps({'rows': len(snapshot['source']), 'differences': differences}))
    sys.exit(int(bool(differences)))
