"""Create a Fusion-ready ZIP containing only the ShapeLab add-in folder."""
from pathlib import Path
import json
import os
import re
import subprocess
import sys
from zipfile import ZIP_DEFLATED, ZipFile


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / 'addin' / 'ShapeLab'
MANIFEST = SOURCE / 'ShapeLab.manifest'

def _commit():
    sha = os.environ.get('GITHUB_SHA', '').strip().lower()
    if re.fullmatch(r'[0-9a-f]{7,40}', sha):
        return sha[:7]
    try:
        out = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=ROOT, capture_output=True, text=True, timeout=5, check=True).stdout.strip().lower()
        return out[:7] if re.fullmatch(r'[0-9a-f]{40}', out) else ''
    except Exception:
        return ''


def main():
    if not SOURCE.is_dir():
        raise SystemExit(f'Add-in source folder not found: {SOURCE}')
    required = ('run.py', 'ShapeLab.py', 'ShapeLab.manifest', '__init__.py')
    missing = [name for name in required if not (SOURCE / name).is_file()]
    if missing:
        raise SystemExit('Required add-in files are missing: ' + ', '.join(missing))

    try:
        version = str(json.loads(MANIFEST.read_text(encoding='utf-8'))['version']).strip()
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise SystemExit(f'Could not read add-in version from {MANIFEST}: {error}')
    if not version or any(char not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._-' for char in version):
        raise SystemExit(f'Invalid version string in {MANIFEST}: {version!r}')

    default_output = ROOT / 'dist' / f'ShapeLab_v{version}.zip'
    output = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else default_output

    output.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(output, 'w', compression=ZIP_DEFLATED) as archive:
        for path in sorted(SOURCE.rglob('*')):
            if not path.is_file() or '__pycache__' in path.parts or path.suffix == '.pyc':
                continue
            archive.write(path, Path('ShapeLab') / path.relative_to(SOURCE))
        archive.writestr('ShapeLab/build.json', json.dumps({'version': version, 'commit': _commit()}, indent=2) + '\n')
    print(f'Created {output}')


if __name__ == '__main__':
    main()
