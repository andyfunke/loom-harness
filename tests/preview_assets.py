"""LA03. A standalone preview cannot depend on a missing sibling."""
from pathlib import Path
import queue
import sys
import uuid

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel

out = Path(sys.argv[1]).resolve()
channel = Channel(out)


def preview(html):
    q = queue.Queue()
    channel.send(dict(op='input', id=uuid.uuid4().hex, text='/preview ' + html), q.put)
    return q.get(timeout=10)


button = '<button onclick="this.textContent=42">Run</button>'
for html in (button, '<a href="notes.html">Notes</a>' + button,
             '<script>let s = "example.js"</script>' + button,
             '<img src="data:image/png;base64,AA==">' + button):
    reply = preview(html)
    assert reply['ok'] and Path(reply['artifact']['path']).read_text() == html

prior = set(out.rglob('*preview.html'))
for dependency in ('<script src="absent.js"></script>', '<img src="missing.png">',
                   '<LINK REL="stylesheet" HREF="site.css">', '<iframe src="other.html"></iframe>'):
    held = preview(button + dependency)
    assert not held['ok'] and 'self-contained' in held['text'] and 'artifact' not in held
    assert set(out.rglob('*preview.html')) == prior
channel.close()
print('LA03 inline preview, navigation, embedded data, missing asset and no-write controls passed')
