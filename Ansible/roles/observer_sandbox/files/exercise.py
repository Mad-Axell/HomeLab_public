"""Run in the offline guest as an unprivileged user. No external endpoints."""
from email import message_from_bytes
import json
import os
from pathlib import Path
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parent))
from observer import Observer, Receiver
from broker import Broker, wait
from sinks import Mailbox, Modem


def negative_cases():
    now = [0]
    modem = Modem()
    modem.available = False
    def load():
        return Receiver('cold.json', 60, 300, 2, monotonic=lambda: now[0])
    def feed(seq, run='a', delta=0, **flags):
        stamp = 1800000000 + now[0]
        body = json.dumps(dict(run=run*32, seq=seq, utc=stamp+delta))
        return plc.receive(body, stamp, **flags)

    plc = load()
    now[0] = 299
    plc.tick(modem.send)
    assert modem.attempts == 0
    now[0] = 300
    plc.tick(modem.send)
    key = plc.s['incident']
    assert key and modem.attempts == 1 and plc.s['last_delivery'] == 'failed'
    plc = load()
    modem.available = True
    now[0] = 359
    plc.tick(modem.send)
    assert modem.attempts == 1
    now[0] = 360
    plc.tick(modem.send)
    assert modem.calls == [(key, 'problem')]
    plc = load()
    assert not plc.receive(b'invalid', 1800000360)
    assert not feed(1, retained=True) and not feed(1, duplicate=True)
    assert not feed(1, delta=-60) and not feed(1, delta=1)
    assert not feed(1, trusted_clock=False) and plc.bad_clock
    assert feed(1) and not feed(1)
    now[0] += 2
    assert not feed(2)
    now[0] += 58
    assert feed(3) and not feed(2)
    now[0] += 60
    assert feed(1, run='b')
    now[0] += 60
    assert not feed(4) and plc.s['incident'] == key
    assert feed(2, run='b')
    plc.tick(modem.send)
    assert modem.calls == [(key, 'problem'), (key, 'resolved')]
    now[0] += 300
    plc.tick(modem.send)
    assert len(modem.calls) == 3 and modem.calls[-1][0] != key
    def refuse(*args):
        raise OSError('Simulated SMTP outage')
    pending = Path('retry.json')
    messages = []
    sent = []
    Observer(pending, {'probe': 10}).cycle(lambda: {}, refuse, sent.append, lambda: 10)
    assert len(sent) == 1
    Observer(pending, {'probe': 10}).cycle(lambda: {'probe': 20},
                                          lambda *m: messages.append(m), sent.append, lambda: 20)
    assert [m[2] for m in messages] == ['problem', 'resolved']
    assert messages[0][0] == messages[1][0] and messages[0][3] == 10
    print('PASS backup mail retry after restart')
    print('PASS cold start, reboot, modem retry, retained, replay, time and recovery')


def check_acl(b):
    for subject in (None, 'broker'):
        try:
            client = b.connect(subject)
        except OSError:
            continue
        client.disconnect()
        raise AssertionError('Invalid or missing client certificate accepted')
    assert not b.send({}, 'outsider')
    assert not b.send({}, 'receiver')
    assert not b.send({}, topic=b.topic + '/other')
    b.listen('#', allowed=False)
    b.listen('/'.join(b.topic.split('/')[:-1]) + '/+', allowed=False)
    b.listen(b.topic + '/other', allowed=False)
    b.listen(name='observer', allowed=False)
    b.listen(name='outsider', allowed=False)
    print('PASS client certificates, wrong publisher, wrong topic, wildcard and reader ACL')


def isolation_checks(b, mailbox, limits):
    for fault in ('blocked', 'path'):
        now = [0]
        plc = Receiver(fault + '-plc.json', 60, 300, 2, lambda: now[0])
        box = Modem()
        observer = Observer(Path(fault + '-observer.json'), limits)
        clock = lambda: 1800000000 + now[0]
        def healthy():
            return dict.fromkeys(limits, clock())
        def blocked():
            raise TimeoutError('Incomplete cycle')
        def unavailable(*args):
            raise OSError('Unavailable')
        client, inbox = b.listen()
        try:
            def deliver():
                observer.cycle(healthy, mailbox.send, b.send, clock)
                wait(client, inbox)
                assert plc.receive(inbox.pop(0).payload, clock())
                plc.tick(box.send)
            deliver()
            now[0] = 60
            try:
                if fault == 'blocked':
                    observer.cycle(blocked, mailbox.send, b.send, clock)
                else:
                    observer.cycle(healthy, mailbox.send, unavailable, clock)
            except OSError:
                pass
            else:
                raise AssertionError('Fault did not interrupt publication')
            assert client.loop(timeout=0.15) == 0 and not inbox and b.proc.poll() is None
            now[0] = 299
            plc.tick(box.send)
            assert not box.calls
            now[0] = 300
            plc.tick(box.send)
            assert len(box.calls) == 1
            deliver()
            now[0] += 60
            deliver()
            assert box.calls == [(box.calls[0][0], 'problem'), (box.calls[0][0], 'resolved')]
        finally:
            client.disconnect()
    print('PASS stalled checks and isolated transport fault with broker running')


def exercise(b, mailbox, limits, live):
    start = time.monotonic()
    virtual = [0]
    mono = time.monotonic if live else lambda: virtual[0]
    utc = time.time if live else lambda: 1800000000 + virtual[0]
    observer = Observer(Path('observer.json'), limits)
    modem = Modem()
    receiver = Receiver('receiver.json', 60, 300, 2, mono)
    healthy = lambda: dict.fromkeys(limits, int(utc()))
    def pause(seconds):
        if live:
            deadline = mono() + seconds
            while mono() < deadline:
                receiver.tick(modem.send)
                time.sleep(min(0.5, max(0, deadline - mono())))
        else:
            virtual[0] += seconds
        receiver.tick(modem.send)

    def transmit(snapshot):
        client, inbox = b.listen()
        try:
            assert observer.cycle(lambda: snapshot, mailbox.send, b.send, utc)
            wait(client, inbox)
            assert len(inbox) == 1
            msg = inbox[0]
            assert msg.qos == 1 and not msg.retain and msg.topic == b.topic
            assert receiver.receive(msg.payload, int(utc()), msg.retain, msg.dup)
            assert not receiver.receive(msg.payload, int(utc()))
            receiver.tick(modem.send)
        finally:
            client.disconnect()

    # Pre-MQTT operation, stale/missing sources and independent reserve delivery.
    for name in limits:
        snapshot = healthy()
        snapshot[name] -= limits[name]
        for _ in range(2):
            observer.cycle(lambda: snapshot, mailbox.send, lambda msg: False, utc)
        observer = Observer(Path('observer.json'), limits)
        observer.cycle(healthy, mailbox.send, lambda msg: False, utc)
    receipts = mailbox.server.receipts
    assert len(receipts) == len(limits) * 2
    for i, name in enumerate(limits):
        a, z = [message_from_bytes(s) for s in receipts[2*i:2*i+2]]
        assert a['Subject'] == 'problem ' + name and z['Subject'] == 'resolved ' + name
        assert a['X-Incident'] == z['X-Incident']
    print('PASS isolated SMTP problem/resolved per source, persistence and deduplication', len(limits))
    b.start()
    check_acl(b)
    isolation_checks(b, mailbox, limits)
    transmit(healthy())
    pause(60)
    down = healthy()
    del down[next(iter(limits))]
    transmit(down)
    last = receiver.s['last']
    assert len(receipts) == 2*len(limits) + 1 and not modem.calls
    print('PASS completed checks publish even on failure, QoS 1, non-retained')
    b.stop()
    try:
        observer.cycle(healthy, mailbox.send, b.send, utc)
    except OSError:
        pass
    else:
        raise AssertionError('Broker loss not detected')
    assert len(receipts) == 2*len(limits) + 2
    pause(max(0, 299 - (mono() - last)))
    assert not modem.calls
    pause(max(0, 300 - (mono() - last)))
    assert len(modem.calls) == 1 and modem.calls[0][1] == 'problem'
    print('PASS offline watchdog timeout', round(mono() - last, 2), 'seconds, one fake SMS')
    receiver = Receiver('receiver.json', 60, 300, 2, mono)
    receiver.tick(modem.send)
    assert len(modem.calls) == 1
    b.start()
    transmit(healthy())
    assert len(modem.calls) == 1
    pause(60)
    transmit(healthy())
    assert modem.calls[1] == (modem.calls[0][0], 'resolved') and len(modem.calls) == 2
    print('PASS two fresh cycles, one recovery, elapsed', round(time.monotonic() - start, 2))


def main():
    if not __debug__ or os.getuid() == 0 or set(os.listdir('/sys/class/net')) - {'lo', 'bonding_masters'}:
        raise SystemExit('Requires unprivileged offline fixture')
    os.umask(0o077)
    config = json.loads(Path(__file__).with_name('settings.json').read_text())
    with tempfile.TemporaryDirectory(dir='/dev/shm') as tmp:
        os.chdir(tmp)
        negative_cases()
        mailbox = Mailbox()
        try:
            broker = Broker(config['topic'])
            try:
                exercise(broker, mailbox, config['signals'], sys.argv[1:] == ['--live'])
            finally:
                broker.stop()
        finally:
            mailbox.close()
            os.chdir('/')


if __name__ == '__main__':
    main()
