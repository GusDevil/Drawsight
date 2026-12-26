"""Private machine state on the site Worker (state/<name>.json in the drawsight-cards bucket), readable and
writable only with this repository's GitHub OIDC token (workflow permission id-token: write)."""
import json, os, urllib.error, urllib.request

CARDS_BASE = os.environ.get('CARDS_BASE_URL', 'https://expressentrydrawsight.com').rstrip('/')
OIDC_VARS = ('ACTIONS_ID_TOKEN_REQUEST_URL', 'ACTIONS_ID_TOKEN_REQUEST_TOKEN')


def available():
    return all(os.environ.get(v) for v in OIDC_VARS)


def oidc_token():
    """A short-lived GitHub OIDC token for audience drawsight-cards; the Worker accepts uploads only with it."""
    url, tok = (os.environ.get(v, '') for v in OIDC_VARS)
    if not (url and tok): raise RuntimeError('No GitHub OIDC token: the workflow needs permission id-token: write.')
    req = urllib.request.Request(url + '&audience=drawsight-cards', headers={'Authorization': f'bearer {tok}'})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)['value']


def state(name, data=None):
    """Read (data=None) or write private machine state kept by the site Worker; needs the workflow's OIDC token."""
    req = urllib.request.Request(f'{CARDS_BASE}/state/{name}.json', method='GET' if data is None else 'PUT',
                                 data=None if data is None else json.dumps(data).encode(),
                                 headers={'Authorization': f'Bearer {oidc_token()}', 'Content-Type': 'application/json', 'User-Agent': 'DrawSight-state'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r) if data is None else data
    except urllib.error.HTTPError as e:
        raise RuntimeError(f'State store refused {name}: HTTP {e.code}') from None
