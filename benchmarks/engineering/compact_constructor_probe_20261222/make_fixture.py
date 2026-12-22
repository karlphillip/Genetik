"""Generate scratch helper from the upstream driver, excluding its main function."""
from pathlib import Path
import hashlib
p=Path("benchmarks/engineering/equation_discovery_20261221/driver.cpp")
data=p.read_bytes()
assert hashlib.sha1(b"blob "+str(len(data)).encode()+b"\0"+data).hexdigest()=="3f13dee637a01f61155dd0759e4ae7c47f77370c"
prefix,separator,_=data.partition(b"\nint main(")
assert separator
Path(__file__).with_name("fixture.hpp").write_bytes(prefix+b"\n")
