"""Short-lived loopback Mosquitto with disposable, mutually authenticated clients."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import time

DEBS = Path('/run/observer-debs/usr')
LIB = DEBS / 'lib/x86_64-linux-gnu'
sys.path.insert(0, str(DEBS / 'lib/python3/dist-packages'))
import paho.mqtt.client as mqtt


def certs():
    def openssl(*args):
        subprocess.run(['openssl', *args], stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, check=True, timeout=6)

    openssl('req', '-x509', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
            '-nodes', '-days', '1', '-subj', '/CN=FixtureCA',
            '-keyout', 'ca.key', '-out', 'ca.crt')
    for name in ['broker', 'observer', 'receiver', 'outsider']:
        openssl('req', '-new', '-newkey', 'ec', '-pkeyopt', 'ec_paramgen_curve:prime256v1',
                '-nodes', '-subj', '/CN=' + name, '-keyout', name + '.key', '-out', name + '.csr')
        Path('extensions').write_text('subjectAltName=IP:127.0.0.1\nextendedKeyUsage=serverAuth\n'
                                      if name == 'broker' else 'extendedKeyUsage=clientAuth\n')
        openssl('x509', '-req', '-days', '1', '-in', name + '.csr', '-CA', 'ca.crt',
                '-CAkey', 'ca.key', '-CAcreateserial', '-extfile', 'extensions', '-out', name + '.crt')


class Broker:
    def __init__(self, topic):
        self.topic = topic
        self.proc = None
        certs()
        with socket.socket() as sock:
            sock.bind(('127.0.0.1', 0))
            self.port = sock.getsockname()[1]
        roles = {'observer': ['publishClientSend'],
                 'receiver': ['subscribeLiteral', 'publishClientReceive'], 'outsider': []}
        config = {
            'defaultACLAccess': dict(publishClientSend=False, publishClientReceive=False,
                                     subscribe=False, unsubscribe=False),
            'clients': [{'username': n, 'roles': [{'rolename': n}]} for n in roles],
            'roles': [{'rolename': n, 'acls': [{'acltype': a, 'topic': topic, 'allow': True}
                                                for a in acl]} for n, acl in roles.items()]}
        Path('policy.json').write_text(json.dumps(config))
        root = Path.cwd()
        Path('broker.conf').write_text(f"""listener {self.port} 127.0.0.1
allow_anonymous false
persistence false
retain_available false
cafile {root}/ca.crt
certfile {root}/broker.crt
keyfile {root}/broker.key
require_certificate true
use_identity_as_username true
plugin {LIB}/mosquitto_dynamic_security.so
plugin_opt_config_file {root}/policy.json
""")

    def start(self):
        env = dict(os.environ, LD_LIBRARY_PATH=str(LIB))
        with open('broker.log', 'ab') as log:
            self.proc = subprocess.Popen([DEBS / 'sbin/mosquitto', '-c', 'broker.conf'],
                                         stdout=log, stderr=log, env=env)
        for _ in range(60):
            if self.proc.poll() is not None:
                raise RuntimeError('Isolated broker failed to start')
            try:
                with socket.create_connection(('127.0.0.1', self.port), timeout=0.1):
                    return
            except OSError:
                time.sleep(0.05)
        raise TimeoutError('Broker readiness')

    def stop(self):
        if self.proc and self.proc.poll() is None:
            self.proc.terminate()
            self.proc.wait(timeout=5)

    def connect(self, name):
        client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
        client.tls_set('ca.crt', name + '.crt' if name else None, name + '.key' if name else None)
        rc = []
        client.on_connect = lambda c, u, f, reason, p: rc.append(reason)
        client.connect('127.0.0.1', self.port, keepalive=30, clean_start=True)
        wait(client, rc)
        if rc[0].is_failure:
            raise ConnectionError('Connection rejected')
        return client

    def send(self, body, name='observer', topic=None):
        client = self.connect(name)
        try:
            rc = []
            client.on_publish = lambda c, u, mid, reason, p: rc.append(reason)
            client.publish(topic or self.topic, json.dumps(body), qos=1, retain=False)
            wait(client, rc)
            return not rc[0].is_failure
        finally:
            client.disconnect()

    def listen(self, topic=None, name='receiver', allowed=True):
        client = self.connect(name)
        rc, inbox = [], []
        client.on_subscribe = lambda c, u, mid, reasons, p: rc.extend(reasons)
        client.on_message = lambda c, u, m: inbox.append(m)
        client.subscribe(topic or self.topic, qos=1)
        wait(client, rc)
        if rc[0].is_failure == allowed:
            raise AssertionError('Incorrect subscription ACL')
        if not allowed:
            client.disconnect()
        return client, inbox


def wait(client, results):
    end = time.monotonic() + 4
    while not results:
        if time.monotonic() >= end or client.loop(timeout=0.1) != mqtt.MQTT_ERR_SUCCESS:
            raise ConnectionError('MQTT exchange did not complete')
