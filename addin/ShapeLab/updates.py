"""Check the latest GitHub release; network only, never installs anything."""
import json
import re
import urllib.request

REPO='der-pw/ShapeLab-for-Fusion'
API_URL=f'https://api.github.com/repos/{REPO}/releases?per_page=5'
_TAG=re.compile(r'^v(\d+)\.(\d+)\.(\d+)(?:-main\.([0-9a-f]{7}))?$')
_LOCAL=re.compile(r'^(\d+)\.(\d+)\.(\d+)')

def parse_tag(tag):
    match=_TAG.match(str(tag or '').strip())
    if not match:
        return None
    return '.'.join(match.group(i) for i in (1,2,3)), match.group(4) or ''

def _tuple(version):
    match=_LOCAL.match(str(version or '').strip())
    return tuple(int(match.group(i)) for i in (1,2,3)) if match else (0,0,0)

def is_newer(local_version, local_commit, remote_version, remote_commit):
    local,remote=_tuple(local_version),_tuple(remote_version)
    if remote!=local:
        return remote>local
    return bool(local_commit and remote_commit and local_commit!=remote_commit)

def fetch_latest(timeout=5):
    """Return {version, commit, tag, url} of the newest release, or None."""
    try:
        request=urllib.request.Request(API_URL,headers={'User-Agent':'ShapeLab-UpdateCheck','Accept':'application/vnd.github+json'})
        with urllib.request.urlopen(request,timeout=timeout) as response:
            releases=json.loads(response.read().decode('utf-8'))
        if not isinstance(releases,list):
            return None
        for release in releases:
            if not isinstance(release,dict) or release.get('draft'):
                continue
            parsed=parse_tag(release.get('tag_name'))
            url=str(release.get('html_url') or '')
            if parsed and url.startswith(f'https://github.com/{REPO}/'):
                version,commit=parsed
                return {'version':version,'commit':commit,'tag':str(release['tag_name']),'url':url}
    except Exception:
        return None
    return None
