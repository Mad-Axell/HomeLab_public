# observer_sandbox

Exercise signal loss on a dedicated offline VM. No external recipients
or physical device operations.

## Requirements

Debian 13 amd64, isolated KVM without NICs, root, Ansible facts, Python 3,
OpenSSL, runuser, nobody and writable /dev/shm. Verify packages against
a signed Debian index and extract them with dpkg-deb -x to /run/observer-debs:
mosquitto 2.0.21, python3-paho-mqtt 2.1.0, libmosquitto1, libcjson1,
libdlt2 and libwebsockets19t64. Also requires libwrap0.
The role installs no persistent services.

## Behavior

Copies scripts and settings.json to /run/observer-fixture. Runs as nobody,
generating a temporary CA, certificates, Dynamic Security policy and a
loopback broker on an ephemeral port in a temporary directory under /dev/shm.
Checks mTLS, exact subscriptions, publish denials and QoS 1 without retain.
Simulates source age and opens incidents on expiry. SMTP uses a loopback
sink, and a counter replaces the modem. No external probes, real SMS,
user notifications or PLC connection. Failed SMTP delivery is retried in the next cycle with the same incident key. State survives reinitialization
within the exercise, and the temporary directory is removed at completion.

Tests use virtual time. An optional --live run waits real 60 s periods and
300 s for the alarm with a stopped broker. Two consecutive signals 45–75 s
apart resolve the incident. Accepted age is 0–59 s with up to 32 retired
runs tracked. This exercises logic only. Physical clock and storage behavior
require separate validation. Shut the guest down after testing.

## Inputs

- `observer_sandbox_approved` (false) — explicit consent, true required.
- `observer_sandbox_topic` (null) — required exact topic.
- `observer_sandbox_signals` (null) — nonempty mapping of labels to seconds.
- `observer_sandbox_debug_mode` (false) — change summaries tagged debug.

No external secrets, handlers or collections. Check/diff mode verifies
prerequisites and predicts file changes, skipping the template if scripts
would change. Only real runs execute the exercise.

## Example

```yaml
- hosts: offline_fixture
  gather_facts: true
  roles:
    - role: observer_sandbox
      vars:
        observer_sandbox_approved: true
        observer_sandbox_topic: "test/health/heartbeat"
        observer_sandbox_signals:
          backend: 900
          daily: 86400
```

```bash
cd /run/observer-fixture
runuser -u nobody -- python3 -I -B -u exercise.py --live
```
