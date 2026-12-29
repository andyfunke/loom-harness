"""Preserve explicit operands on read-only GitHub repository metadata requests."""
import json
import re

from . import environment

FIELDS = ('nameWithOwner', 'description', 'defaultBranchRef', 'isPrivate', 'isArchived',
          'stargazerCount', 'forkCount', 'createdAt', 'updatedAt', 'pushedAt')
REPO = r'[a-zA-Z0-9][a-zA-Z0-9-]{0,38}/[a-zA-Z0-9_.-]{1,100}'


def lookup(c, text, offered):
    # Only unambiguous read requests use this path. Never infer another repository.
    if not re.match(r"^(?:please )?(?:look up|show|get|fetch|read|return|what is)\b", text, re.I):
        return None
    if not re.search(r'\bgithub\b', text, re.I):
        return None
    fields = [key for key in FIELDS if re.search(r'\b' + key + r'\b', text, re.I)]
    matches = re.findall(r'(?<![\w./:-])(' + REPO + r')(?![\w/-])', text)
    if not fields or not matches:
        return None
    if len(matches) != 1 or len(fields) != 1:
        raise ValueError('Which single repository and field should I read?')
    if re.search(r"\b(?:never|without|not|avoid|don['’]t|no)\b", text, re.I):
        raise ValueError('Repository lookup withheld. Please clarify the permitted operation.')
    repo = matches[0].rstrip('.')
    if not repo.split('/')[1]:
        raise ValueError('Supply a complete repository name.')
    field = fields[0]
    columns = ','.join(dict.fromkeys(['nameWithOwner', field]))
    request = dict(tool='gh', arguments=['repo', 'view', repo, '--json', columns])
    c.check_discovery()
    result = environment.invoke(c, request, offered=offered)
    data = environment.proposed_files(result['stdout'])
    if (not isinstance(data, dict) or not isinstance(data.get('nameWithOwner'), str)
            or data['nameWithOwner'].casefold() != repo.casefold() or field not in data):
        raise ValueError('GitHub returned a different repository or omitted the requested field.')
    c.event('tool', 'local output', dict(tool='gh', pid=result['pid'], repository=repo, field=field))
    return c.reply(json.dumps({field: data[field]}, ensure_ascii=False), process=result)
