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
$label = '[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?';
if (!in_array($mode, ['check', 'apply'], true)
    || !in_array($state, ['present', 'absent'], true)
    || !preg_match("/^$label$/D", $name)
    || !preg_match("/^$label(\\.$label)+$/D", $domain)
    || strlen("$name.$domain") > 253
    || filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4) === false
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
if ($matches && (count($matches) !== 1 || ($matches[0]['ip'] ?? '') !== $address)) {
    fail_override('The requested name is already assigned a different address or duplicate record.');
}
if (!$remove && $matches) {
    printf("PRESENT %s -> %s\n", $fqdn, $address);
    exit(0);
}
if ($remove && !$matches) {
    printf("ABSENT %s\n", $fqdn);
    exit(0);
}
if ($remove && !empty($matches[0]['aliases']['item'])) {
    fail_override('The retired record has DNS aliases that require an explicit migration.');
}
if ($mode === 'check') {
    printf("WOULD %s %s -> %s\n", $remove ? 'REMOVE' : 'ADD', $fqdn, $address);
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

if ($remove) {
    $desired = array_filter($hosts, static fn(array $record): bool => normalized_name($record) !== $fqdn);
} else {
    $desired = $hosts;
    $desired[] = ['host' => $name, 'domain' => $domain, 'ip' => $address, 'descr' => $description];
}
$action = $remove ? 'removed' : 'added';
write_hosts($desired, "Ansible $action Unbound host override $fqdn");
if (services_unbound_configure(false) !== 0) {
    $current = current_hosts();
    if ($remove) {
        foreach ($current as $record) {
            if (normalized_name($record) === $fqdn) {
                fail_override('Unbound reload failed and the name changed concurrently.');
            }
        }
        $current[] = $matches[0];
    } else {
        $current = array_filter($current, static fn(array $record): bool =>
            normalized_name($record) !== $fqdn || ($record['ip'] ?? '') !== $address);
    }
    write_hosts($current, "Ansible rolled back failed Unbound host override $fqdn");
    if (services_unbound_configure(false) !== 0) {
        fail_override('Unbound reload failed after restoring the prior host overrides.');
    }
    fail_override('Unbound reload failed and the prior host overrides were restored.');
}
printf("%s %s -> %s\n", $remove ? 'REMOVED' : 'ADDED', $fqdn, $address);
