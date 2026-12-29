"""LA06. Controlled XLSX inputs, independent reader, no provider or process grant."""
from pathlib import Path
import queue
import sys
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from loom import Channel
from constellation.application import Conversation

out = Path(sys.argv[1]).resolve()
channel = Channel(out / 'profile')
book = out / 'orders.xlsx'
prompt = 'Sum Amount by Category and check units before adding.'


def ask(text):
    q = queue.Queue()
    channel.send(dict(id=uuid.uuid4().hex, op='input', text=text,
                      attachments=[str(book)]), q.put)
    return q.get(timeout=15)


# Test-only optional writer and independent reader. The installed product needs neither.
# Run using a test environment with openpyxl.
import openpyxl


def write(rows):
    w = openpyxl.Workbook()
    w.active.append(['Category', 'Amount', 'Unit'])
    for row in rows:
        w.active.append(row)
    w.save(book)


rows = [('Fuel', 17.25, 'USD'), ('Bus', 2, 'USD'), ('Fuel', -3.10, 'USD')]
with patch.object(Conversation, 'model', side_effect=AssertionError('unexpected model')) as model:
    for text, data in [(prompt, rows), ('/totals', list(reversed(rows)))]:
        write(data)
        answer = ask(text)
        assert answer['ok'] and 'artifact' in answer, answer['text']
        output = Path(answer['artifact']['path'])
        values = openpyxl.load_workbook(output, data_only=True)
        assert list(values.active.values) == [
            ('Category', 'Total', 'Unit'), ('Bus', 2, 'USD'), ('Fuel', 14.15, 'USD')]
        formulas = openpyxl.load_workbook(output)
        assert formulas.active['B3'].value.startswith('=SUM(')
        assert sorted(values['Source'].values, key=str) == sorted(
            [('Category', 'Amount', 'Unit'), *rows], key=str)
    write(rows + [('Fuel', 1, 'EUR')])
    held = ask(prompt)
    assert not held['ok'] and 'unit' in held['text'].lower() and '?' in held['text']
    assert 'artifact' not in held
    for value in ('=2+2', None, True):
        write([('Fuel', value, 'USD')])
        assert not ask('/totals')['ok']
    write(rows)
    assert not ask('/totals ignored')['ok']
    model.assert_not_called()
channel.close()
print('LA06 totals, independent reopen, formulas, shuffle, mixed units and invalid rows passed')
