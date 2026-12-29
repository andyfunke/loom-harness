"""Explicit, portable transfer of selected material, independent of profile authority."""
import base64
import hashlib
import io
import json
import re
import zipfile

from . import environment


LIMIT = 128 * 1024 ** 2


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read(c, path):
    if c.call('stat', path=path)['size'] > LIMIT:
        raise ValueError('Project transfer exceeds 128 MiB')
    raw = base64.b64decode(c.call('read', path=path)['data'], validate=True)
    if len(raw) > LIMIT:
        raise ValueError('Project transfer exceeds 128 MiB')
    return raw


def export(c, name):
    branch = c.branch()
    if not branch:
        raise ValueError('Select the revision to export')
    item = branch[-1]
    source = item['content'].encode()
    manifest = dict(format='loom-project-1', revision=item['id'], source=digest(source), artifact=None)
    if manifest['source'] != item['sha256']:
        raise ValueError('Selected revision changed')
    payload = {'source.txt':source}
    if name:
        matches = [a for a in c.state['artifacts'] if a['name'] == name]
        if len(matches) != 1:
            raise ValueError('Choose one exact exported filename')
        saved = matches[0]
        data = read(c, saved['path'])
        if digest(data) != saved['sha256']:
            raise ValueError('Saved file changed')
        manifest['artifact'] = dict(name=name, sha256=saved['sha256'])
        payload['artifact.bin'] = data
    payload['manifest.json'] = json.dumps(manifest).encode()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, 'w') as z:
        for key, raw in payload.items():
            z.writestr(key, raw)
    if buffer.tell() > LIMIT:
        raise ValueError('Project transfer exceeds 128 MiB')
    result = environment.deliver(c, 'project.zip', buffer.getvalue())
    result['text'] += '\nKeep this SHA-256 separately for restore: ' + result['artifact']['sha256']
    return result


def verify(raw, expected):
    if digest(raw) != expected:
        raise ValueError('Archive differs from the supplied SHA-256')
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        names = sorted(z.namelist())
        if (names not in (['manifest.json', 'source.txt'], ['artifact.bin', 'manifest.json', 'source.txt'])
                or any(m.compress_type != zipfile.ZIP_STORED or m.filename != m.orig_filename
                       or m.file_size != m.compress_size for m in z.infolist())
                or sum(m.file_size for m in z.infolist()) > LIMIT
                or z.getinfo('manifest.json').file_size > 4096):
            raise ValueError('Invalid project archive layout')
        manifest = environment.proposed_files(z.read('manifest.json').decode())
        if (not isinstance(manifest, dict) or set(manifest) != {'format','revision','source','artifact'}
                or manifest['format'] != 'loom-project-1'
                or not re.fullmatch('[a-f0-9]{32}', manifest['revision'])):
            raise ValueError('Invalid project manifest')
        source = z.read('source.txt')
        if digest(source) != manifest['source']:
            raise ValueError('Selected revision changed')
        artifact = manifest['artifact']
        data = z.read('artifact.bin') if 'artifact.bin' in names else None
        if data is not None:
            if (not isinstance(artifact, dict) or set(artifact) != {'name','sha256'}
                    or not re.fullmatch('[a-zA-Z0-9_.-]{1,200}', artifact['name'])
                    or digest(data) != artifact['sha256']):
                raise ValueError('Saved file differs from the manifest')
        elif artifact is not None:
            raise ValueError('Saved file missing from archive')
        return manifest, source.decode(), data


def restore(c, path, expected):
    if not re.fullmatch('[a-fA-F0-9]{64}', expected):
        raise ValueError('Supply the SHA-256 recorded when exporting')
    if any(c.state.get(k) for k in ('messages','artifacts','jobs','wheels','custom','pending','approved','agent_tools')):
        raise ValueError('Restore into a new, empty thread')
    manifest, content, data = verify(read(c, path), expected.lower())
    # Never extract a supplied path or import conversation settings, tools or grants.
    saved = None
    if data is not None:
        saved = environment.deliver(c, 'restored.bin', data)['artifact']
        saved['original_name'] = manifest['artifact']['name']
    item = c.add('user', content, source=manifest['source'], project_revision=manifest['revision'])
    text = 'Restored selected revision ' + item['id'][:8]
    if saved:
        text += '\nRestored ' + saved['original_name'] + ' as ' + saved['path']
    return c.reply(text, revision=item['id'], project_revision=manifest['revision'], artifact=saved)
