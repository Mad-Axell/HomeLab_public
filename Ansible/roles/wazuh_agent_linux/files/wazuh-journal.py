"""Project only recognized authentication failures into the offline Wazuh feed."""
import datetime
import json
import os
from pathlib import Path
import re
import subprocess
import time

ROOT = Path('/run/wazuh-journal')
USER = r'[a-zA-Z_][a-zA-Z0-9_.-]{0,31}'
PAM = re.compile(r'pam_unix\((login|sshd|sudo|su|su-l):auth\): authentication failure;')
SUDO = re.compile(rf'\s*({USER})\s*:\s*(command not allowed|user NOT in sudoers)\s*(?:;|$)')


def project(entry):
    source = entry.get('_COMM')
    message = entry.get('MESSAGE')
    pid = entry.get('_PID', '')
    if not isinstance(message, str) or not re.fullmatch(r'[0-9]{1,9}', pid):
        return None
    if source not in ('sudo', 'sshd', 'sshd-session', 'login', 'su', 'pamtester'):
        return None
    refusal = SUDO.match(message) if source == 'sudo' else None
    auth = PAM.match(message)
    if refusal:
        body = f'{refusal[1]} : {refusal[2]}'
    elif auth:
        # Never pass free text, command arguments, TTY input or environment fields.
        name = re.search(rf'(?:^|\s)user=({USER})(?:\s|$)', message)
        # The empty logname field selects the PAM decoder without copying a login.
        body = auth[0] + ' logname= user=' + (name[1] if name else 'unknown')
    else:
        return None
    loginuid = entry.get('_AUDIT_LOGINUID', '')
    if re.fullmatch(r'[0-9]{1,10}', loginuid) and int(loginuid) < 4294967295:
        body += ' loginuid=' + loginuid
    stamp = datetime.datetime.fromtimestamp(int(entry['__REALTIME_TIMESTAMP']) / 1000000)
    return f'{stamp:%b %e %T} localhost {source}[{pid}]: {body}'


def main():
    statefile = ROOT / 'cursor.json'
    state = json.loads(statefile.read_text()) if statefile.exists() else {}
    args = ['/usr/bin/journalctl', '--boot', '--quiet', '--no-pager', '--output=json',
            '--output-fields=_COMM,_PID,_AUDIT_LOGINUID,MESSAGE']
    if state.get('cursor'):
        args.append('--after-cursor=' + state['cursor'])
    else:
        args.append('--since=@' + str(int(time.time()) - 6))
    args.extend('_COMM=' + name for name in ('sudo', 'sshd', 'sshd-session', 'su', 'login', 'pamtester'))
    feed = ROOT / 'events.log'
    with feed.open('a', encoding='utf-8') as out, subprocess.Popen(args, stdout=subprocess.PIPE) as proc:
        for record in proc.stdout:
            entry = json.loads(record)
            line = project(entry)
            if line:
                print(line, file=out)
            state['cursor'] = entry['__CURSOR']
        if proc.wait() != 0:
            raise SystemExit('Journal read failed')
        now = int(time.time())
        if now - state.get('beat', 0) >= 60:
            stamp = datetime.datetime.fromtimestamp(now)
            print(f'{stamp:%b %e %T} localhost wazuhfixture: journal-check epoch={now}', file=out)
            state['beat'] = now
    temp = ROOT / 'cursor.tmp'
    temp.write_text(json.dumps(state))
    os.replace(temp, statefile)


if __name__ == '__main__':
    main()
