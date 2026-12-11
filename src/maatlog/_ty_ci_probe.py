# Temporary: proves CI fails on a type error (reverted in the next commit).
def _probe(value: int) -> int:
    return value


_probe("not an int")
