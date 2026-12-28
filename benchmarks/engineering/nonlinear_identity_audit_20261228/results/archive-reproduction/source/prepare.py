"""Extract the archived training generator without modifying either checkout."""
from hashlib import sha256
from pathlib import Path
import sys

def checked(path, expected):
    data = Path(path).read_bytes()
    if sha256(data).hexdigest() != expected:
        raise ValueError('archive hash '+str(path))
    return data.decode('utf-8')

if __name__ == '__main__':
    text = checked(Path(sys.argv[1])/'fixtures.cpp',
                   '2198a4515c817df0334d0ce8a6763ce25d29fae110b9bee71c9d82edc186e9c0')
    prefix, marker, _ = text.partition('std::pair<bool,bool> boundary(')
    if not marker:
        raise ValueError('fixture layout')
    with (Path(sys.argv[2])/'archived_law.hpp').open('x') as out:
        out.write(prefix)
