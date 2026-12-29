"""Check explicit HTML asset references. This is not a script or CSS sandbox."""
from html.parser import HTMLParser


class PreviewAssets(HTMLParser):
    def handle_starttag(self, tag, attrs):
        resources = {
            'script': ('src',), 'img': ('src', 'srcset'), 'audio': ('src',),
            'video': ('src', 'poster'), 'source': ('src', 'srcset'), 'track': ('src',),
            'iframe': ('src',), 'embed': ('src',), 'object': ('data',),
            'image': ('href', 'xlink:href'), 'use': ('href', 'xlink:href'),
        }
        if tag == 'link' and any(name == 'rel' and 'stylesheet' in (value or '').lower().split()
                                 for name, value in attrs):
            resources['link'] = ('href',)
        for name, value in attrs:
            if name not in resources.get(tag, ()):
                continue
            ref = (value or '').strip()
            if name == 'srcset':
                raise ValueError('Use a single embedded image for a self-contained preview.')
            if not ref.startswith('#') and not ref.lower().startswith('data:'):
                raise ValueError(f'Preview requires self-contained HTML. Embed the {tag} {name} resource.')


def check_embedded(html):
    parser = PreviewAssets()
    parser.feed(html)
    parser.close()
