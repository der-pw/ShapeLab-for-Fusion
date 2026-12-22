"""Write versioned, per-commit GitHub Release metadata to GITHUB_OUTPUT."""
import json
import os
import re
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / 'addin' / 'ShapeLab' / 'ShapeLab.manifest'


def main():
    version = str(json.loads(MANIFEST.read_text(encoding='utf-8'))['version']).strip()
    commit = os.environ.get('GITHUB_SHA', '')[:7]
    output = os.environ.get('GITHUB_OUTPUT')
    if not re.fullmatch(r'[A-Za-z0-9._-]+', version):
        raise SystemExit(f'Invalid version in {MANIFEST}: {version!r}')
    if not re.fullmatch(r'[0-9a-f]{7}', commit):
        raise SystemExit('GITHUB_SHA is missing or invalid; this script must run in GitHub Actions.')
    if not output:
        raise SystemExit('GITHUB_OUTPUT is missing; this script must run in GitHub Actions.')
    with open(output, 'a', encoding='utf-8') as stream:
        stream.write(f'version={version}\n')
        stream.write(f'tag=v{version}-main.{commit}\n')
    print(f'Release tag: v{version}-main.{commit}')


if __name__ == '__main__':
    main()
