"""Check the sender timestamp of a real agent alert, independent of monitord."""
import json
import os
from pathlib import Path
import re
import sys
import time

ROOT = Path('/run/wazuh-freshness')
ALERTS = Path('/var/ossec/logs/alerts/alerts.json')


def newest(stream, agent, now, latest):
    for line in stream:
        if b'journal-check epoch=' not in line or not line.endswith(b'\n'):
            continue
        alert = json.loads(line)
        source = alert.get('agent', {})
        if (source.get('name') != agent or source.get('id') in (None, '000')
                or alert.get('rule', {}).get('id') != '100211'
                or alert.get('location') != '/run/wazuh-journal/events.log'):
            continue
        found = re.search(r' wazuhfixture: journal-check epoch=([0-9]{10})$', alert.get('full_log', ''))
        if found and latest < int(found[1]) <= now:
            latest = int(found[1])
    return latest


def evaluate(now, first, latest):
    if now - (latest or first) >= 300:
        return 'critical'
    return 'healthy' if latest else 'waiting'


def main(agent):
    statefile = ROOT / 'state.json'
    state = json.loads(statefile.read_text()) if statefile.exists() else {}
    now = int(time.time())
    if state.get('agent') != agent:
        state = {'agent': agent, 'since': now}
    latest = state.get('last_signal', 0)
    try:
        with ALERTS.open('rb') as alerts:
            stat = os.fstat(alerts.fileno())
            if stat.st_ino == state.get('inode') and stat.st_size >= state.get('offset', 0):
                alerts.seek(state['offset'])
            start = alerts.tell()
            latest = newest(alerts, agent, now, latest)
            end = alerts.tell()
            if end > start:
                alerts.seek(end - 1)
                if alerts.read(1) != b'\n':
                    end = start
            state.update(inode=stat.st_ino, offset=end)
    except FileNotFoundError:
        pass
    status = evaluate(now, state['since'], latest)
    if status != state.get('status'):
        priority = 2 if status == 'critical' else 5
        print(f'<{priority}>Wazuh collection {status} agent={agent} last_signal={latest}')
    state.update(status=status, last_signal=latest, checked=now)
    tmp = ROOT / 'state.tmp'
    tmp.write_text(json.dumps(state))
    os.replace(tmp, statefile)


if __name__ == '__main__':
    main(sys.argv[1])
