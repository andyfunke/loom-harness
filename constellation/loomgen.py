"""Read-only GitHub counts. Unrelated chat and explicit /tool stay on their own paths."""
import re
from dataclasses import dataclass

REPO = r'[A-Za-z0-9][A-Za-z0-9-]*/[A-Za-z0-9_.-]+'
METRICS = {'stars': ('stargazerCount', 'stargazers_count'),
           'forks': ('forkCount', 'forks_count')}


@dataclass(frozen=True)
class Count:
    repo: str
    metric: str
    api: bool

    @property
    def field(self):
        return METRICS[self.metric][int(self.api)]

    def proposal(self):
        args = (['api', 'repos/' + self.repo, '--jq', '.' + self.field] if self.api else
                ['repo', 'view', self.repo, '--json', self.field])
        return dict(tool='gh', arguments=args)


def identify(text, proposal):
    if not re.search(r'\bgithub\b', text, re.I) or not re.search(
            r'\b(how many|number of|count|total)\b', text, re.I):
        return None
    metrics = [m for m in METRICS if re.search(r'\b' + m[:-1] + r's?\b', text, re.I)]
    if not metrics:
        return None
    names = {s.rstrip('.') for s in re.findall(
        r'(?<![\w./-])(?:https://github\.com/)?(' + REPO + r')(?![\w/-])', text)}
    if len(names) != 1 or len(metrics) != 1:
        raise ValueError('Specify one GitHub owner/repository and one count.')
    repo = names.pop()
    if not re.fullmatch(REPO, repo) or repo.endswith('/..'):
        raise ValueError('Invalid repository')
    args = proposal['arguments']
    if (not isinstance(proposal['tool'], str) or proposal['tool'].casefold() != 'gh'
            or not isinstance(args, list) or not all(isinstance(a, str) for a in args)):
        raise ValueError('Expected a read-only GitHub CLI proposal')
    api = args[:1] == ['api']
    if api and len(args) >= 2 and args[1].lstrip('/').startswith('repos/'):
        target = args[1].lstrip('/')[6:]
        tail = args[2:]
    elif args[:2] == ['repo', 'view'] and len(args) >= 3:
        target = args[2].removeprefix('https://github.com/')
        tail = args[3:]
    else:
        raise ValueError('Unsupported GitHub read operation')
    if target.casefold() != repo.casefold():
        if re.fullmatch(REPO, target) or not re.fullmatch(r'[\w.?\-]+', target):
            raise ValueError('Conflicting repository. Check the proposed target.')
    count = Count(repo, metrics[0], api)
    if len(tail) == 1 and tail[0].startswith('--json='):
        tail = ['--json', tail[0][7:]]
    if tail:
        flags = ('--jq', '-q') if api else ('--json',)
        if len(tail) != 2 or tail[0] not in flags or not re.fullmatch(r'\.?[a-zA-Z_]\w*', tail[1]):
            raise ValueError('Unsupported GitHub count arguments')
        field = tail[1].removeprefix('.')
        if field not in (*METRICS[count.metric], count.metric):
            raise ValueError('Unresolved GitHub field')
    return count
