"""Run with python -B -I tests/bundle.py SCRATCH [INSTALLED_ROOT]."""
import sys
from pathlib import Path
from types import ModuleType

root = Path(sys.argv[2]).resolve() if len(sys.argv) > 2 else Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
from constellation.factory import Factory, load_script

skill = root / 'constellation/skills/chiron-constellation'
scripts = skill / 'scripts'
resources = dict(data_root=sys.argv[1], skill=skill, package=root / 'constellation/package')
foreign = ModuleType('telemetry')
foreign.__file__ = str(Path(sys.argv[1]) / 'telemetry.py')
sys.modules['telemetry'] = foreign
try:
    Factory(resources)
except ImportError as err:
    assert 'telemetry' in str(err), err
else:
    raise AssertionError('Accepted foreign telemetry')
assert sys.modules.pop('telemetry') is foreign
# An existing entry later on the path must not give an unrelated module priority.
shadow = Path(sys.argv[1]).resolve() / 'shadow'
shadow.mkdir(exist_ok=True)
with (shadow / 'telemetry.py').open('x', encoding='utf8') as out:
    out.write("raise AssertionError('Imported unrelated telemetry')")
sys.path.insert(0, str(shadow))
sys.path.append(str(scripts))
factory = Factory(resources)
assert factory.modules and factory.procedure('horus')
# The pinned dispatcher now defers telemetry to its swarm transport.
transport = load_script('swarm', scripts / 'swarm.py')
assert transport.telemetry is sys.modules['telemetry']
assert 'governor' not in sys.modules
for name in ('telemetry', 'lightboard_link', 'chiron'):
    assert Path(sys.modules[name].__file__).resolve() == scripts / (name + '.py')
assert Factory(resources).modules == factory.modules
assert sys.path.count(str(scripts)) == 1
print('Verified bundled dispatcher dependencies and foreign-module refusal')
