<?php
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/interfaces.inc');
require_once('/etc/inc/filter.inc');
require_once('/etc/inc/shaper.inc');
require_once('/etc/inc/ipsec.inc');
require_once('/etc/inc/vpn.inc');
require_once('/etc/inc/services.inc');

function stop_path(string $message): never {
    fwrite(STDERR, $message . PHP_EOL);
    exit(1);
}

$mode = $argv[1] ?? '';
$input = json_decode(base64_decode($argv[2] ?? '', true) ?: '{}', true);
$source = $input['source'] ?? '';
$destination = $input['destination'] ?? '';
$port = filter_var($input['port'] ?? '', FILTER_VALIDATE_INT, ['options' => ['min_range' => 1, 'max_range' => 65535]]);
$interface = $input['interface'] ?? '';
$gateway = $input['gateway'] ?? '';
$description = $input['description'] ?? '';
foreach ([$source, $destination, $gateway] as $address) {
    if (!filter_var($address, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4 | FILTER_FLAG_NO_RES_RANGE)) {
        stop_path('Expected three exact IPv4 addresses.');
    }
}
if (!in_array($mode, ['check', 'apply'], true)
    || count(array_unique([$source, $destination, $gateway])) !== 3
    || $port === false || !preg_match('/^(lan|opt[0-9]+)$/D', $interface)
    || !preg_match('/^[A-Za-z0-9 ()_-]{6,80}$/D', $description)
    || get_interface_ip($interface) !== $gateway) {
    stop_path('The requested identity or interface differs from preflight.');
}

$rule = [
    'type' => 'pass', 'interface' => $interface, 'ipprotocol' => 'inet', 'protocol' => 'tcp',
    'descr' => $description, 'source' => ['address' => "$source/32"],
    'destination' => ['address' => "$destination/32", 'port' => strval($port)],
];
$revision = hash_file('sha256', '/conf/config.xml');
config_read_file(false, false);
$rules = config_get_path('filter/rule', []);
$matching = array_values(array_filter($rules, static fn(array $item): bool => ($item['descr'] ?? '') === $description));
if ($matching) {
    $existing = $matching[0];
    unset($existing['tracker'], $existing['created'], $existing['updated']);
    if (count($matching) !== 1 || $existing != $rule) {
        stop_path('The managed rule differs from the requested TCP path.');
    }
    echo "PRESENT\n";
    exit(0);
}
if ($mode === 'check') {
    echo "WOULD ADD\n";
    exit(0);
}

$lock = fopen('/var/run/pfsense-ansible-tcp-path.lock', 'ce');
if ($lock === false || !flock($lock, LOCK_EX | LOCK_NB)) {
    stop_path('Another exact TCP path transaction is active.');
}
if (!is_string($revision) || hash_file('sha256', '/conf/config.xml') !== $revision) {
    stop_path('The pfSense configuration changed while planning the rule.');
}
$tracker = time();
$used = array_map(static fn(array $item): string => strval($item['tracker'] ?? ''), $rules);
while (in_array(strval($tracker), $used, true)) {
    $tracker++;
}
$rule['tracker'] = strval($tracker);
array_unshift($rules, $rule);
config_set_path('filter/rule', $rules);
write_config("Ansible added $description");
if (filter_configure_sync(false) !== 0) {
    config_read_file(false, false);
    $active = config_get_path('filter/rule', []);
    $prior = array_filter($active, static fn(array $item): bool => strval($item['tracker'] ?? '') !== strval($tracker));
    config_set_path('filter/rule', array_values($prior));
    write_config("Ansible rolled back $description");
    if (filter_configure_sync(false) !== 0) {
        stop_path('The original rule list was restored but the native reload still failed.');
    }
    stop_path('The new TCP path failed native reload and was rolled back.');
}
echo "ADDED\n";
