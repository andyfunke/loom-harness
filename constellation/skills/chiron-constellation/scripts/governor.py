"""Load the offline copy of the canonical Governer from the verified register."""
import hashlib
import json
from pathlib import Path

def verified_source():
    root = Path(__file__).resolve().parent
    ref = root.parent / 'references'
    register = (ref / 'constellation-lock.json').read_bytes()
    template = json.loads((ref / 'universe-template.json').read_bytes())
    if hashlib.sha256(register).hexdigest() != template['source_register_sha256']:
        raise ValueError('changed source register')
    pin = json.loads(register)['governer']
    data = (root / 'governer.pin').read_bytes()
    if (pin['repo'] != 'andyfunke/governer' or pin['repository_path'] != 'governor.py'
            or len(data) != pin['bytes'] or hashlib.sha256(data).hexdigest() != pin['sha256']):
        raise ValueError('changed Governer binding')
    return data, pin

_source, PIN = verified_source()
exec(compile(_source, str(Path(__file__).with_name('governer.pin')), 'exec'))
