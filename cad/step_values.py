"""Share repeated numeric values in OCCT text exports for the Q6A assembly."""

import re


def compact_step(path):
    """Reuse identical geometric values. Keep topology, names and precision."""
    # The OCCT writer emits a new origin, direction and vector even when
    # their values repeat. Only share unnamed, single-line value records.
    value = re.compile(
        rb"^(#\d+) = ((?:DIRECTION|CARTESIAN_POINT)\('',\([-.+0-9E,]+\)\);)$"
    )
    vector = re.compile(rb"^(#\d+) = VECTOR\('',(#\d+),([-.+0-9E]+)\);$")
    assign = re.compile(rb"^(#\d+) = ")
    tokens = re.compile(rb"'(?:[^']|'')*'|#\d+")
    canonical, aliases, vectors = {}, {}, []
    with path.open("rb") as source:
        for line in source:
            match = value.match(line)
            if match:
                key, point = match.groups()
                first = canonical.setdefault(point, key)
                if first != key:
                    aliases[key] = first
            elif line.startswith(b"#") and b" = VECTOR(" in line:
                match = vector.match(line)
                if match:
                    vectors.append(match.groups())

    # A VECTOR can precede its DIRECTION in the STEP text.
    for key, direction, length in vectors:
        pair = aliases.get(direction, direction), length
        first = canonical.setdefault(pair, key)
        if first != key:
            aliases[key] = first

    def reuse(match):
        key = match.group()
        return aliases.get(key, key)

    temporary = path.with_suffix(".tmp")
    with path.open("rb") as source, temporary.open("wb") as target:
        for line in source:
            entry = assign.match(line)
            if entry:
                key = entry[1]
                if key in aliases:
                    continue
                target.write(key + b"=")
                line = line[entry.end():]
            target.write(tokens.sub(reuse, line))
    temporary.replace(path)
