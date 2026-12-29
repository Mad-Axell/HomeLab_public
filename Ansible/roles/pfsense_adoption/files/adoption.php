<?php
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/services.inc');

function ensure_ok($ok, $msg) {
    if (!$ok) throw new RuntimeException($msg);
}

function alias_ip($name, $replace = null) {
    $cmd = '/sbin/pfctl -t ' . escapeshellarg($name) . ' -T ';
    if ($replace !== null) {
        exec($cmd . 'replace ' . escapeshellarg($replace) . ' 2>/dev/null', $unused, $rc);
        ensure_ok($rc === 0, 'PF table update failed');
    }
    exec($cmd . 'show', $lines, $rc);
    ensure_ok($rc === 0 && count($lines) === 1, 'Expected one active alias member');
    return trim($lines[0]);
}

function subnet_index($config, $network) {
    $indices = array_keys(array_filter($config['Dhcp4']['subnet4'],
        fn($s) => $s['subnet'] === $network));
    ensure_ok(count($indices) === 1, 'Unexpected DHCP subnet count');
    return $indices[0];
}

function native_plan($config, $network, $records, $option, $stage) {
    $index = subnet_index($config, $network);
    $s = &$config['Dhcp4']['subnet4'][$index];
    foreach ($records as $binding) {
        $matches = array_filter($s['reservations'] ?? [], fn($h) =>
            strtolower($h['hw-address'] ?? '') === $binding['mac']
            || ($h['ip-address'] ?? '') === $binding['ipaddr']
            || ($h['hostname'] ?? '') === $binding['hostname']);
        $want = ['ip-address'=>$binding['ipaddr'], 'hw-address'=>$binding['mac'], 'hostname'=>$binding['hostname']];
        if (!$matches && $stage) $s['reservations'][] = $want;
        else ensure_ok(count($matches) === 1 && array_intersect_key(reset($matches), $want) == $want,
            'Native reservation mismatch');
    }
    $opts = array_filter($s['option-data'] ?? [], fn($o) =>
        ($o['code'] ?? null) == 43 || ($o['name'] ?? '') === 'vendor-encapsulated-options');
    $sub = array_filter($s['option-data'] ?? [], fn($o) =>
        ($o['space'] ?? '') === 'vendor-encapsulated-options-space');
    if (!$opts && !$sub && $stage) {
        foreach ($option as $entry) $s['option-data'][] = $entry;
    } else {
        $o = reset($opts);
        $child = reset($sub);
        ensure_ok(count($opts) === 1 && count($sub) === 1 && ($o['always-send'] ?? false)
            && ($o['data'] ?? '') === '' && ($child['code'] ?? 0) === 1 && !($child['csv-format'] ?? true)
            && strtoupper(str_replace(':','',$child['data'])) === str_replace(':','',$option[1]['data']),
            'Native option mismatch');
    }
    return $config;
}

function read_fields($paths) {
    config_read_file(false, false);
    $result = [];
    foreach ($paths as $path) $result[$path] = config_get_path($path);
    return $result;
}

function store_fields($fields, $comment) {
    foreach ($fields as $path=>$value) {
        if ($value === null) config_del_path($path);
        else config_set_path($path, $value);
    }
    write_config($comment);
}

function reload_dhcp($network, $records, $option, $verify, $verify_pilot = null) {
    exec('/usr/bin/pgrep -x kea-dhcp4', $previous);
    services_dhcpd_configure('inet');
    for ($i=0; $i<20; $i++) {
        $running = [];
        exec('/usr/bin/pgrep -x kea-dhcp4', $running);
        if (count($running) !== 1 || in_array($running[0], $previous, true)) {
            sleep(1);
            continue;
        }
        $socket = @stream_socket_client('unix:///var/run/kea/kea4-ctrl-socket', $errno, $err, 2);
        if ($socket) {
            stream_set_timeout($socket, 3);
            fwrite($socket, '{"command":"config-get"}');
            $raw = json_decode(stream_get_contents($socket),true);
            fclose($socket);
            $reply = $raw[0] ?? $raw;
            if (($reply['result'] ?? -1) === 0 && isset($reply['arguments']['Dhcp4']['subnet4'])) {
                if ($verify) {
                    $disk = json_decode(file_get_contents('/usr/local/etc/kea/kea-dhcp4.conf'),true,512,JSON_THROW_ON_ERROR);
                    foreach ([$disk,$reply['arguments']] as $actual) {
                        if ($verify_pilot) $verify_pilot($actual);
                        else native_plan($actual,$network,$records,$option,false);
                    }
                }
                return;
            }
        }
        sleep(1);
    }
    throw new RuntimeException('DHCP service verification failed');
}

function pilot_rules($command) {
    exec('/sbin/pfctl -a userrules/ansible_adoption -P ' . $command . ' 2>/dev/null', $lines, $rc);
    ensure_ok($rc===0, 'Temporary PF operation failed');
    return $lines;
}

function pilot_native($config, $network, $binding, $present, $stage) {
    $index = subnet_index($config, $network);
    $s = &$config['Dhcp4']['subnet4'][$index];
    foreach ($s['option-data'] ?? [] as $o)
        ensure_ok(($o['code'] ?? 0) != 43 && ($o['name'] ?? '') !== 'vendor-encapsulated-options'
            && ($o['space'] ?? '') !== 'vendor-encapsulated-options-space','Existing subnet vendor option');
    $found = false;
    foreach ($s['reservations'] ?? [] as $i=>$h) {
        if (($h['ip-address'] ?? '') !== $binding['ip-address']
            && strtolower($h['hw-address'] ?? '') !== $binding['hw-address']) continue;
        ensure_ok(!$found && ($h['ip-address'] ?? '') === $binding['ip-address']
            && strtolower($h['hw-address'] ?? '') === $binding['hw-address'], 'Temporary lease collision');
        $found = true;
        if ($stage && !$present) {
            array_splice($s['reservations'],$i,1);
        } else {
            $check = $s;
            $check['option-data'] = $h['option-data'] ?? [];
            native_plan(['Dhcp4'=>['subnet4'=>[$check]]],$network,[],$binding['option-data'],false);
        }
    }
    if ($stage && $present && !$found) $s['reservations'][] = $binding;
    else ensure_ok($stage || $found === $present,'Temporary lease drift');
    return $config;
}

function pilot($p, $args, $apply, $rev, $opt) {
    $t = $p['temporary'];
    $iface = $t['scope'];
    $src = $t['source'];
    $dest = $p['ip'];
    $present = $t['state']==='present';
    ensure_ok(($present || $t['state']==='absent') && preg_match('/^(lan|opt[0-9]+)$/D',$iface)
        && $p['scope'] !== $iface && is_ipaddrv4($src) && alias_ip($p['alias'])===$dest, 'Invalid temporary path');
    $real = get_real_interface($iface);
    $gw = get_interface_ip($iface);
    $bits = get_interface_subnet($iface);
    $subnet = gen_subnet($gw,$bits)."/$bits";
    $scope = config_get_path("dhcpd/$iface",[]);
    $lo = $scope['range']['from'] ?? '';
    $hi = $scope['range']['to'] ?? '';
    ensure_ok(preg_match('/^[a-zA-Z0-9_.]+$/D',$real) && isset($scope['enable']) && empty($scope['pool'])
        && is_ipaddrv4($lo) && is_ipaddrv4($hi) && (ip2long($src)<ip2long($lo) || ip2long($src)>ip2long($hi))
        && ip_in_subnet($src,$subnet) && !ip_in_subnet($dest,$subnet)
        && !in_array($src,[$gw,gen_subnet($gw,$bits),gen_subnet_max($gw,$bits)]), 'Invalid temporary scope');
    $devices = array_values(array_filter($p['devices'],fn($d)=>$d['name']===$t['device']));
    ensure_ok(count($devices)===1,'Unknown device');
    $mac = strtolower($devices[0]['mac']);
    $map = ['mac'=>$mac,'ipaddr'=>$src,'descr'=>'Ansible temporary adoption',
        'custom_kea_config'=>base64_encode(json_encode(['option-data'=>$opt]))];
    $path = "dhcpd/$iface/staticmap";
    $before = read_fields([$path]);
    $rows = $before[$path] ?? [];
    $found = false;
    foreach ($rows as $i=>$item) {
        if (strtolower($item['mac'] ?? '')!==$mac && ($item['ipaddr'] ?? '')!==$src) continue;
        ensure_ok(!$found && $item==$map,'Temporary map collision');
        $found = true;
        if (!$present) array_splice($rows,$i,1);
    }
    if (!$found && $present) $rows[] = $map;
    $after = [$path=>$rows ?: null];
    $dhcp = $found !== $present;
    $binding = ['ip-address'=>$src,'hw-address'=>$mac,'option-data'=>$opt];
    $disk = json_decode(file_get_contents('/usr/local/etc/kea/kea-dhcp4.conf'),true,512,JSON_THROW_ON_ERROR);
    pilot_native($disk,$subnet,$binding,$found,false);
    $candidate = pilot_native($disk,$subnet,$binding,$present,true);
    $file = tmpfile();
    ensure_ok($file && fwrite($file,json_encode($candidate,JSON_THROW_ON_ERROR)) && fflush($file),'Cannot stage pilot');
    exec('/usr/local/sbin/kea-dhcp4 -t '.escapeshellarg(stream_get_meta_data($file)['uri']).' >/dev/null 2>&1',$out,$rc);
    fclose($file);
    ensure_ok($rc===0,'Kea rejected candidate');
    exec('/sbin/pfctl -sr 2>/dev/null',$root,$rc);
    ensure_ok($rc===0 && in_array('anchor "userrules/*" all',$root,true),'Missing PF anchor');
    $file = tmpfile();
    foreach (['tcp','udp'] as $proto) {
        $port = $t[$proto];
        ensure_ok(is_int($port) && $port>0 && $port<65536,'Invalid port');
        fwrite($file,"pass in quick on $real inet proto $proto from $src to $dest port $port keep state (if-bound)\n");
    }
    fflush($file);
    $target = '-o none -R -f '.escapeshellarg(stream_get_meta_data($file)['uri']);
    $rules = pilot_rules('-nv '.$target);
    $old = pilot_rules('-sr');
    ensure_ok(count($rules)===2 && (!$old || $old===$rules),'Anchor drift');
    $want = $present ? $rules : [];
    if (!$dhcp && $old===$want) { echo "ADOPTION CURRENT\n"; return; }
    if (!$apply) { echo "ADOPTION CHANGE $rev\n"; return; }
    ensure_ok($rev===($args[4] ?? '') && $rev===hash_file('sha256','/conf/config.xml')
        && pilot_rules('-sr')===$old,'Revision drift');
    $written = false;
    try {
        if ($dhcp) {
            store_fields($after,'Ansible temporary device reservation');
            $written = true;
            ensure_ok(read_fields([$path])==$after,'Temporary map readback failed');
            reload_dhcp($subnet,[],[],true,fn($c)=>pilot_native($c,$subnet,$binding,$present,false));
        }
        ensure_ok(pilot_rules('-sr')===$old,'Anchor drift');
        if ($old!==$want) pilot_rules($present ? $target : '-F rules');
        ensure_ok(pilot_rules('-sr')===$want,'Temporary PF verification failed');
        echo "ADOPTION APPLIED\n";
    } catch (Throwable $e) {
        if (pilot_rules('-sr')===$want && $old!==$want) pilot_rules($old ? $target : '-F rules');
        if ($written) {
            ensure_ok(read_fields([$path])==$after,'Concurrent edit, manual recovery needed');
            store_fields($before,'Restore prior device reservation');
            reload_dhcp($subnet,[],[],true,fn($c)=>pilot_native($c,$subnet,$binding,$found,false));
        }
        throw new RuntimeException('Restored prior settings after error: '.($e instanceof RuntimeException ? $e->getMessage() : 'runtime error'));
    }
}

function reconcile($args) {
    $apply = $args[1] === 'apply';
    ensure_ok($apply || $args[1] === 'check', 'Unknown mode');
    $p = json_decode(base64_decode($args[2], true), true, 512, JSON_THROW_ON_ERROR);
    $old = $args[3];
    $iface = $p['scope'];
    $ip = $p['ip'];
    $alias = $p['alias'];
    ensure_ok(preg_match('/^(lan|opt[0-9]+)$/D',$iface) && preg_match('/^[A-Za-z][A-Za-z0-9_]*$/D',$alias)
        && is_ipaddrv4($ip) && is_ipaddrv4($old) && $old !== $ip, 'Invalid target');
    if ($apply) {
        $lock = fopen('/var/run/ansible-dhcp-adoption.lock','ce');
        ensure_ok($lock && flock($lock,LOCK_EX|LOCK_NB), 'Transaction already active');
    }
    $rev = hash_file('sha256','/conf/config.xml');
    $base = "dhcpd/$iface";
    $maps = "$base/staticmap";
    $custom = "$base/custom_kea_config";
    $aliases = 'aliases/alias';
    $paths = [$maps,$custom,$aliases];
    $before = read_fields($paths);
    $after = $before;
    $scope = config_get_path($base,[]);
    $gateway = get_interface_ip($iface);
    $prefix = get_interface_subnet($iface);
    $network = gen_subnet($gateway, $prefix)."/$prefix";
    $lo = $scope['range']['from'] ?? '';
    $hi = $scope['range']['to'] ?? '';
    ensure_ok(dhcp_is_backend('kea') && isset($scope['enable']) && ip_in_subnet($ip,$network)
        && is_ipaddrv4($lo) && is_ipaddrv4($hi) && empty($scope['pool']), 'Unexpected Kea scope or pool');
    $records = [];
    foreach ($p['devices'] as $d) {
        $mac = strtolower($d['mac']);
        $addr = $d['ip'];
        $name = $d['name'];
        ensure_ok(preg_match('/^[0-9a-f]{2}(:[0-9a-f]{2}){5}$/D',$mac) && !(hexdec(substr($mac,0,2)) & 1)
            && $mac !== '00:00:00:00:00:00' && preg_match('/^[a-z0-9][a-z0-9-]{0,62}$/D',$name)
            && is_ipaddrv4($addr) && ip_in_subnet($addr,$network) && !in_array($addr,[$ip,$gateway,gen_subnet($gateway,$prefix),gen_subnet_max($gateway,$prefix)])
            && (ip2long($addr)<ip2long($lo) || ip2long($addr)>ip2long($hi)), 'Invalid reservation');
        $want = ['mac'=>$mac,'ipaddr'=>$addr,'hostname'=>$name];
        $found = 0;
        foreach (config_get_path('dhcpd',[]) as $i=>$ds) foreach (($ds['staticmap'] ?? []) as $m) {
            if (strtolower($m['mac'] ?? '') !== $mac && ($m['ipaddr'] ?? '') !== $addr
                && strtolower($m['hostname'] ?? '') !== $name) continue;
            if (!empty($p['temporary']) && $i === $p['temporary']['scope']
                && $name === $p['temporary']['device'] && ($m['descr'] ?? '') === 'Ansible temporary adoption'
                && ($m['ipaddr'] ?? '') === $p['temporary']['source'] && ($m['mac'] ?? '') === $mac) continue;
            ensure_ok($i === $iface && array_intersect_key($m,$want) == $want && ++$found === 1, 'Conflicting static lease');
        }
        if (!$found) $after[$maps][] = $want;
        $records[] = $want;
    }
    foreach (['mac','ipaddr','hostname'] as $k)
        ensure_ok($records && count(array_unique(array_column($records,$k))) === count($records),'Duplicate device');
    $hex = '01:04:'.strtoupper(implode(':',str_split(bin2hex(inet_pton($ip)),2)));
    ensure_ok($hex === strtoupper($p['option43']), 'Controller option mismatch');
    // Kea 3 uses an empty option 43 container and a typed suboption payload.
    $opt = [
        ['code'=>43,'always-send'=>true],
        ['code'=>1,'space'=>'vendor-encapsulated-options-space','csv-format'=>false,'data'=>substr($hex,6)]
    ];
    $data = ['option-data'=>$opt];
    ensure_ok(empty($before[$custom]) || json_decode(base64_decode($before[$custom]),true) == $data, 'Existing custom options');
    $after[$custom] = base64_encode(json_encode($data));
    $matches = array_filter($before[$aliases],fn($a)=>$a['name']===$alias);
    $idx = array_key_first($matches);
    $current = $matches[$idx]['address'] ?? '';
    ensure_ok(count($matches)===1 && $matches[$idx]['type']==='host' && in_array($current,[$old,$ip],true)
        && alias_ip($alias)===$current,'Alias drift');
    $after[$aliases][$idx]['address'] = $ip;
    $after[$aliases][$idx]['detail'] = str_replace($old,$ip,$matches[$idx]['detail'] ?? '');
    $native = json_decode(file_get_contents('/usr/local/etc/kea/kea-dhcp4.conf'),true,512,JSON_THROW_ON_ERROR);
    $dhcp = $before[$maps] !== $after[$maps] || $before[$custom] !== $after[$custom];
    $candidate = native_plan($native,$network,$records,$opt,$dhcp);
    if (!empty($p['temporary'])) {
        ensure_ok(!$dhcp && $current===$ip && $before===$after,'Base configuration drift');
        pilot($p,$args,$apply,$rev,$opt);
        return;
    }
    $tmp = tmpfile();
    ensure_ok($tmp && fwrite($tmp,json_encode($candidate,JSON_THROW_ON_ERROR)) && fflush($tmp),'Cannot stage DHCP');
    exec('/usr/local/sbin/kea-dhcp4 -t '.escapeshellarg(stream_get_meta_data($tmp)['uri']).' >/dev/null 2>&1',$out,$rc);
    fclose($tmp);
    ensure_ok($rc===0, 'Kea rejected candidate');
    if ($before === $after) { echo "ADOPTION CURRENT\n"; return; }
    if (!$apply) { echo "ADOPTION CHANGE $rev\n"; return; }
    ensure_ok($rev===($args[4] ?? '') && $rev===hash_file('sha256','/conf/config.xml'),'Revision drift');
    store_fields($after,'Ansible controller discovery and device bindings');
    try {
        ensure_ok(read_fields($paths) == $after,'Published configuration mismatch');
        if ($dhcp) reload_dhcp($network,$records,$opt,true);
        ensure_ok(alias_ip($alias)===$current && alias_ip($alias,$ip)===$ip,'Alias verification failed');
        echo "ADOPTION APPLIED\n";
    } catch (Throwable $e) {
        ensure_ok(read_fields($paths)==$after,'Concurrent edit, manual recovery needed');
        store_fields($before,'Roll back controller discovery');
        ensure_ok(alias_ip($alias,$current)===$current,'Alias rollback failed');
        if ($dhcp) reload_dhcp($network,$records,$opt,false);
        throw new RuntimeException('Restored prior settings after error: '.($e instanceof RuntimeException ? $e->getMessage() : 'runtime error'));
    }
}

try { reconcile($argv); }
catch (Throwable $e) {
    fwrite(STDERR, ($e instanceof RuntimeException ? $e->getMessage() : 'Native validation failed at line '.$e->getLine())."\n");
    exit(1);
}
