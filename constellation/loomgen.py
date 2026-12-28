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


def recover_missing(text, offered):
    """Lower an unambiguous, standalone read if generation omitted the invocation."""
    if 'gh' not in offered:
        return None
    match = re.fullmatch(
        rf'\s*(?:how many|(?:what is )?(?:the )?(?:number of|total))\s+'
        rf'(stars|forks)\s+(?:does|for|on)\s+(?:https://github\.com/)?({REPO})'
        r'(?: have)? on github(?: right now| today| currently)?[?.!]*\s*', text, re.I)
    if not match:
        return None
    return Count(match[2].rstrip('.'), match[1].lower(), False).proposal()


def identify(text, proposal, heal=None):
    if not re.search(r'\bgithub\b', text, re.I) or not re.search(
            r'\b(how many|number of|count|total)\b', text, re.I):
        return None
    metrics = [m for m in METRICS if re.search(r'\b' + m[:-1] + r's?\b', text, re.I)]
    if not metrics:
        return None
    if re.search(r"\b(?:do not|don't|never|without)\b", text, re.I):
        raise ValueError('Check the requested tool restrictions before using GitHub.')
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
    # A bare search for the named repository can resolve directly. Never
    # select an item from search results or carry arbitrary search options.
    if (len(args) == 3 and args[0] == 'search' and args[1] in ('repo', 'repos')
            and args[2].casefold() in (repo.casefold(), repo.split('/')[1].casefold())):
        return Count(repo, metrics[0], False)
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
            if api or not heal or heal(count) != count.field:
                raise ValueError('Unresolved GitHub field')
    return count


def select(c, count, offered):
    from . import environment
    help_request = dict(tool='gh', arguments=['repo', 'view', '--help'])
    help_text = environment.invoke(c, help_request, offered=offered)['stdout']
    match = re.search(r'(?m)^JSON FIELDS[ \t]*\r?\n((?:[ \t]+[^\n]+\n?)+)', help_text)
    if not match or len(match[1]) > 8192:
        raise ValueError('Missing bounded GitHub field list')
    fields = [s.strip() for s in match[1].split(',')]
    if (count.field not in fields or len(fields) > 200 or
            not all(re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,63}', s) for s in fields)):
        raise ValueError('Unsupported GitHub field list')
    # One inference, with no command, repository, error prose or process output.
    message = ('Which available field represents the total number of repository ' +
               count.metric + '? Copy one exact field name. Output that identifier alone.\n' +
               '\n'.join(fields))
    choice = c.model([dict(role='user', content=message)], 'chat',
                     ticket=c.occurrence + '/field', quiet=True).strip()
    if choice not in fields:
        raise ValueError('Field outside the installed interface')
    return choice


def answer(count, result):
    from .environment import proposed_files
    value = proposed_files(result['stdout'].strip())
    if not count.api:
        if not isinstance(value, dict) or set(value) != {count.field}:
            raise ValueError('Missing requested GitHub count')
        value = value[count.field]
    if type(value) is not int or value < 0:
        raise ValueError('Expected a nonnegative GitHub count')
    return f'{count.repo} has {value} {count.metric if value != 1 else count.metric[:-1]} on GitHub.'
