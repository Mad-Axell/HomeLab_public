<?php
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');

function ensure_metric(bool $valid): void {
    if (!$valid) {
        throw new RuntimeException('Firewall metrics key precondition failed');
    }
}

$mode = $argv[1] ?? '';
$state = $argv[2] ?? '';
$source = $argv[3] ?? '';
$pub = trim(base64_decode($argv[4] ?? '', true) ?: '');
ensure_metric(in_array($mode, ['check', 'apply'], true) && in_array($state, ['present', 'absent'], true));
ensure_metric(filter_var($source, FILTER_VALIDATE_IP, FILTER_FLAG_IPV4 | FILTER_FLAG_NO_RES_RANGE) !== false);
$lock = fopen('/var/run/service-metrics-key.lock', 'ce');
ensure_metric($lock !== false && flock($lock, LOCK_EX | LOCK_NB));
$revision = hash_file('sha256', '/conf/config.xml');
config_read_file(false, false);
$owners = array_filter(config_get_path('system/user', []), static fn($u) => (string)($u['uid'] ?? '') === '0');
ensure_metric(count($owners) === 1);
$field = 'system/user/' . array_key_first($owners) . '/authorizedkeys';
$before = config_get_path($field, '');
$old = base64_decode($before, true);
$path = '/root/.ssh/authorized_keys';
ensure_metric(is_string($old) && is_dir(dirname($path)) && !is_link($path) && !is_link(dirname($path)));
$readKeys = static fn() => file_exists($path) ? file_get_contents($path) : '';
ensure_metric($readKeys() === $old && (empty($old) || str_ends_with($old, "\n")));

// No user input is interpolated into the command. Do not execute SSH_ORIGINAL_COMMAND.
$code = <<<'PHP'
if (getenv("SSH_ORIGINAL_COMMAND") !== "metrics") { exit(64); }
require_once("/etc/inc/gwlb.inc");
$gateways = [];
foreach (return_gateways_status(true) as $name => $g) {
    if (isset($g["monitor_disable"])) { continue; }
    $gateways[$name] = ["delay" => (float)$g["delay"], "loss" => (float)$g["loss"], "online" => (int)($g["status"] === "online")];
}
exec("/sbin/pfctl -si", $lines, $rc);
if ($rc || !$gateways || !preg_match("/current entries +([0-9]+)/", implode(" ", $lines), $m)) { exit(1); }
echo json_encode(["gateways" => $gateways, "pf" => ["current_pf_states" => (int)$m[1]]], JSON_THROW_ON_ERROR);
PHP;
$command = '/usr/local/bin/php -r ' . escapeshellarg(str_replace("\n", ' ', $code));
$prefix = 'restrict,from="' . $source . '",command="' . addcslashes($command, "\\\"") . '" ssh-ed25519 ';
$label = ' service-metrics-pf';
$found = array_values(array_filter(explode("\n", $old), static fn($line) => str_ends_with($line, $label)));
ensure_metric(count($found) <= 1);
if ($state === 'present') {
    if ($mode === 'check' && $pub === '') {
        ensure_metric(!$found);
        echo "CHANGE\n";
        exit(0);
    }
    ensure_metric(preg_match('/^ssh-ed25519 ([A-Za-z0-9+\/]{68})(?: [^\r\n]*)?$/D', $pub, $parts) === 1);
    $line = $prefix . $parts[1] . $label;
    ensure_metric(!$found || $found[0] === $line);
    ensure_metric(substr_count($old, $parts[1]) === count($found));
    $new = $found ? $old : $old . $line . "\n";
} else {
    ensure_metric(!$found || str_starts_with($found[0], $prefix));
    $new = $found ? str_replace($found[0] . "\n", '', $old) : $old;
}
if ($old === $new) {
    echo "PRESENT\n";
    exit(0);
}
if ($mode === 'apply') {
    $tmp = tempnam(dirname($path), '.metrics-');
    try {
        ensure_metric($tmp && chmod($tmp, 0600) && file_put_contents($tmp, $new) === strlen($new));
        ensure_metric(hash_file('sha256', '/conf/config.xml') === $revision && $readKeys() === $old);
        config_set_path($field, base64_encode($new));
        write_config('Update restricted firewall metrics reader');
        config_read_file(false, false);
        ensure_metric(config_get_path($field, '') === base64_encode($new));
        if ($readKeys() !== $old || !rename($tmp, $path)) {
            config_set_path($field, $before);
            write_config('Revert restricted firewall metrics reader');
            throw new RuntimeException('Runtime key publication failed');
        }
        ensure_metric($readKeys() === $new);
    } finally {
        if ($tmp && file_exists($tmp)) { unlink($tmp); }
    }
}
echo "CHANGE\n";
