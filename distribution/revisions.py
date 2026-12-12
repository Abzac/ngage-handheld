"""Export pinned companion repositories as checkout inputs for Actions."""
import json
import os
from pathlib import Path
import re


if __name__ == '__main__':
    pins = json.loads(Path(__file__).with_name('revisions.json').read_bytes())
    owner = os.environ['GITHUB_REPOSITORY_OWNER']
    if set(pins) != {'catalog', 'unicorn', 'ngvm', 'eka'}:
        raise ValueError('Missing companion repository')
    with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
        for key, pin in pins.items():
            repo = pin['repository']
            if not re.fullmatch(r'(?:[\w.-]+/)?[\w.-]+', repo) or not re.fullmatch('[a-f0-9]{40}', pin['commit']):
                raise ValueError('Invalid repository or Git commit for ' + key)
            print(f"{key}_repo={repo if '/' in repo else owner+'/'+repo}", file=output)
            print(f"{key}_ref={pin['commit']}", file=output)
