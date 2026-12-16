<?php
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/services.inc');
require_once('/etc/inc/unbound.inc');

function fail_override(string $message): never {
    fwrite(STDERR, $message . PHP_EOL);
    exit(1);
}

function normalized_name(array $record): string {
    return strtolower(rtrim(($record['host'] ?? '') . '.' . ($record['domain'] ?? ''), '.'));
}

function current_hosts(): array {
    config_read_file(false, false);
    return config_get_path('unbound/hosts', []);
}

function write_hosts(array $hosts, string $reason): void {
    config_set_path('unbound/hosts', array_values($hosts));
    write_config($reason);
}

$mode = $argv[1] ?? '';
$input = json_decode(base64_decode($argv[2] ?? '', true) ?: '{}', true);
$name = strtolower($input['host'] ?? '');
$domain = strtolower($input['domain'] ?? '');
$address = $input['ip'] ?? '';
$description = $input['descr'] ?? '';
$state = $input['state'] ?? 'present';
$previousAddress = $input['replace_from'] ?? null;
$label = '[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?';
if (!in_array($mode, ['check', 'apply'], true)
    || !in_array($state, ['present', 'absent'], true)
    || !preg_match("/^$label$/D", $name)
    || !preg_match("/^$label(\\.$label)+$/D", $domain)
    || strlen("$name.$domain") > 253
    || filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4) === false
    || ($previousAddress !== null && ($state !== 'present'
        || filter_var($previousAddress, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4) === false
        || $previousAddress === $address))
    || !is_string($description)
    || strlen($description) > 160
    || preg_match('/[[:cntrl:]]/', $description)) {
    fail_override('Invalid DNS host override input.');
}

$fqdn = "$name.$domain";
$revision = hash_file('sha256', '/conf/config.xml');
$hosts = current_hosts();
if (!config_path_enabled('unbound')) {
    fail_override('Enable the native DNS Resolver before managing its host overrides.');
}

$matches = [];
foreach ($hosts as $record) {
    if (normalized_name($record) === $fqdn) {
        $matches[] = $record;
    }
    foreach (($record['aliases']['item'] ?? []) as $alias) {
        if (normalized_name($alias) === $fqdn) {
            fail_override('The requested name is already assigned as a DNS alias.');
        }
    }
}

$remove = $state === 'absent';
if (count($matches) > 1) {
    fail_override('The requested name has duplicate DNS records.');
}
$existing = $matches[0] ?? null;
$actual = $existing['ip'] ?? null;
if (!$remove && $actual === $address) {
    printf("PRESENT %s -> %s\n", $fqdn, $address);
    exit(0);
}
if ($remove && $existing === null) {
    printf("ABSENT %s\n", $fqdn);
    exit(0);
}
$replace = $previousAddress !== null;
if (($replace && $actual !== $previousAddress)
    || (!$replace && $existing !== null && $actual !== $address)) {
    fail_override('The requested name no longer matches the expected current record.');
}
if (($remove || $replace) && !empty($existing['aliases']['item'])) {
    fail_override('The existing record has DNS aliases that require an explicit migration.');
}
$operation = $remove ? 'REMOVE' : ($replace ? 'REPLACE' : 'ADD');
if ($mode === 'check') {
    printf("WOULD %s %s -> %s\n", $operation, $fqdn, $address);
    exit(0);
}

// Do not pass the transaction lock to the restarted resolver process.
$lock = fopen('/var/run/pfsense-ansible-host-override.lock', 'ce');
if ($lock === false || !flock($lock, LOCK_EX | LOCK_NB)) {
    fail_override('Another DNS host override transaction is active.');
}
if (!is_string($revision) || hash_file('sha256', '/conf/config.xml') !== $revision) {
    fail_override('The pfSense configuration changed while planning the override.');
}

$new = ['host' => $name, 'domain' => $domain, 'ip' => $address, 'descr' => $description];
$desired = $hosts;
if ($remove || $replace) {
    foreach ($hosts as $index => $record) {
        if (normalized_name($record) === $fqdn) {
            if ($remove) {
                unset($desired[$index]);
            } else {
                $desired[$index] = array_replace($record, $new);
            }
            break;
        }
    }
} else {
    $desired[] = $new;
}
write_hosts($desired, "Ansible $operation Unbound host override $fqdn");
if (services_unbound_configure(false) !== 0) {
    $current = current_hosts();
    $position = null;
    foreach ($current as $index => $record) {
        if (normalized_name($record) !== $fqdn) {
            continue;
        }
        if ($remove || ($record['ip'] ?? '') !== $address || $position !== null) {
            fail_override('Unbound reload failed and the name changed concurrently.');
        }
        $position = $index;
    }
    if ($remove) {
        $current[] = $existing;
    } elseif ($position === null) {
        fail_override('Unbound reload failed and the new record is missing.');
    } elseif ($replace) {
        $current[$position] = $existing;
    } else {
        unset($current[$position]);
    }
    write_hosts($current, "Ansible rolled back failed Unbound host override $fqdn");
    if (services_unbound_configure(false) !== 0) {
        fail_override('Unbound reload failed after restoring the prior host overrides.');
    }
    fail_override('Unbound reload failed and the prior host overrides were restored.');
}
printf("%s %s -> %s\n", $remove ? 'REMOVED' : ($replace ? 'REPLACED' : 'ADDED'), $fqdn, $address);
