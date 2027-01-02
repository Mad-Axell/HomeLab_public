"""Offline observer and receiver logic. All delivery endpoints are injected."""
import json
import os
import re
import time
import uuid
from pathlib import Path


def save(path, data):
    tmp = path.with_suffix('.tmp')
    with tmp.open('w') as stream:
        json.dump(data, stream)
        stream.flush()
        os.fsync(stream.fileno())
    tmp.replace(path)


class Observer:
    def __init__(self, path, limits):
        self.path = path
        self.limits = limits
        self.run = uuid.uuid4().hex
        self.seq = 0
        self.open = json.loads(path.read_text()) if path.exists() else {}

    def cycle(self, read, mail, publish, now=time.time):
        # No heartbeat may be generated if acquiring the snapshots hangs.
        data = read()
        utc = int(now())
        for name, ttl in self.limits.items():
            stamp = data.get(name)
            failed = type(stamp) is not int or not 0 <= utc - stamp < ttl
            if failed and name not in self.open:
                self.open[name] = {'id': uuid.uuid4().hex, 'sent': False, 'opened': utc}
                save(self.path, self.open)
            incident = self.open.get(name)
            if not incident:
                continue
            if not incident['sent']:
                try:
                    mail(incident['id'], name, 'problem', incident['opened'])
                except OSError:
                    continue
                incident['sent'] = True
                save(self.path, self.open)
            if not failed:
                try:
                    mail(incident['id'], name, 'resolved', utc)
                except OSError:
                    continue
                del self.open[name]
                save(self.path, self.open)
        self.seq += 1
        # The payload carries only cycle liveness, never service state.
        return publish({'run': self.run, 'seq': self.seq, 'utc': int(now())})


class Receiver:
    """A monotonic timer that does not require MQTT to run or to open an incident."""
    def __init__(self, path, interval, timeout, recovery, monotonic=time.monotonic):
        self.path = Path(path)
        self.interval, self.timeout, self.recovery = interval, timeout, recovery
        self.clock = monotonic
        self.start = self.clock()
        boot = Path('/proc/sys/kernel/random/boot_id').read_text().strip()
        self.s = json.loads(self.path.read_text()) if self.path.exists() else {
            'incident': None, 'seq': 0, 'utc': 0, 'run': None, 'past': [],
            'pending': [], 'last': self.start, 'boot': boot}
        if self.s['boot'] != boot:
            self.s.update(last=self.start, boot=boot)
            for item in self.s['pending']:
                item['next'] = self.start
        self.streak = 0
        self.bad_clock = False
        save(self.path, self.s)

    def expire(self):
        if not self.s['incident'] and self.clock() - self.s['last'] >= self.timeout:
            self.s['incident'] = uuid.uuid4().hex
            self.streak = 0
            self.enqueue('problem')

    def enqueue(self, kind):
        self.s['pending'].append(dict(id=self.s['incident'], kind=kind, tries=0, next=self.clock()))
        if kind == 'resolved':
            self.s['incident'] = None
        save(self.path, self.s)

    def tick(self, sms):
        self.expire()
        queue = self.s['pending']
        if not queue or self.clock() < queue[0]['next']:
            return
        item = queue[0]
        try:
            sms(item['id'], item['kind'])
        except OSError:
            item['tries'] += 1
            item['next'] = self.clock() + min(900, 60 * 2 ** min(4, item['tries'] - 1))
            self.s['last_delivery'] = 'failed'
        else:
            queue.pop(0)
            self.s['last_delivery'] = 'accepted'
        save(self.path, self.s)

    def receive(self, body, utc, retained=False, duplicate=False, trusted_clock=True):
        self.expire()
        self.bad_clock = not trusted_clock
        if retained or duplicate or self.bad_clock or len(body) > 256:
            return False
        try:
            msg = json.loads(body)
        except (ValueError, UnicodeError):
            return False
        if type(msg) is not dict or set(msg) != {'run', 'seq', 'utc'}:
            return False
        run, seq, stamp = msg['run'], msg['seq'], msg['utc']
        state = self.s
        if (type(run) is not str or not re.fullmatch('[a-f0-9]{32}', run)
                or type(seq) is not int or not 0 < seq < 2**63 or type(stamp) is not int
                or not 0 <= utc - stamp < self.interval or stamp <= state['utc']
                or run in state['past'] or (run == state['run'] and seq <= state['seq'])):
            return False
        elapsed = self.clock() - state['last']
        # A burst of queued messages must not qualify as two live cycles.
        if state['run'] and elapsed < self.interval * 0.75:
            return False
        adjacent = (seq == state['seq'] + 1 and run == state['run']
                    and elapsed <= self.interval * 1.25
                    and self.interval * 0.75 <= stamp - state['utc'] <= self.interval * 1.25)
        if state['run'] and run != state['run']:
            state['past'] = (state['past'] + [state['run']])[-32:]
        self.streak = self.streak + 1 if adjacent else 1
        state.update(seq=seq, utc=stamp, run=run, last=self.clock())
        if state['incident'] and self.streak >= self.recovery:
            self.enqueue('resolved')
        save(self.path, state)
        return True
