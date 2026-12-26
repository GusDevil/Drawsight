"""Print the site Worker's last heartbeat tick (it starts runs GitHub's schedule drops) and warn when it looks wrong."""
import json
from datetime import datetime, timezone


def problems(beat, now):
    """What is wrong with the last tick, in plain words (empty when it is fine)."""
    if not beat or not beat.get('at'):
        return ['The heartbeat has never recorded a tick: its 30-minute timer is not running on the Worker.']
    out = []
    age = (now - datetime.fromisoformat(beat['at'].replace('Z', '+00:00'))).total_seconds() / 60
    if age > 75: out.append(f'The heartbeat last ticked {round(age)} minutes ago: its 30-minute timer has stopped.')
    if not beat.get('key'): out.append('The heartbeat has no GH_DISPATCH_TOKEN secret on the Worker, so it cannot start runs.')
    for c in beat.get('checks', []):
        if c.get('read') != 200: out.append(f"GitHub refused the heartbeat's key when reading {c['file']} runs (HTTP {c.get('read')}).")
        if 'start' in c and c['start'] != 204: out.append(f"GitHub refused the heartbeat's key when starting {c['file']} (HTTP {c['start']}).")
    return out


if __name__ == '__main__':
    from machine_state import state
    beat = state('heartbeat')
    print('Heartbeat:', json.dumps(beat))
    for p in problems(beat, datetime.now(timezone.utc)): print(f'::warning::{p}')
