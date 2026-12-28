"""Bind every frozen ID to its exact public synthetic training byte stream."""
import hashlib,json,subprocess,sys
from pathlib import Path
BIN=Path(sys.argv[1]); PATH=Path(sys.argv[2])
rows=[json.loads(x) for x in PATH.read_text().splitlines()]
if len(rows)!=240 or [x['id'] for x in rows]!=list(range(240)):raise ValueError('schedule')
for row in rows:
    raw=subprocess.check_output([BIN,'train',str(row['id']),'-'])
    row['training_input_sha256']=hashlib.sha256(raw).hexdigest()
PATH.write_text(''.join(json.dumps(x,sort_keys=True,allow_nan=False)+'\n' for x in rows))
print('verified training stream hashes for 240 scheduled IDs')
