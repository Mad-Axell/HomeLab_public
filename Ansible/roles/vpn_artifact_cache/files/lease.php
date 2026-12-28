<?php
require_once('/etc/inc/config.inc');
require_once('/etc/inc/functions.inc');
require_once('/etc/inc/interfaces.inc');
require_once('/etc/inc/filter.inc');
require_once('/etc/inc/shaper.inc');
require_once('/etc/inc/ipsec.inc');
require_once('/etc/inc/vpn.inc');
require_once('/etc/inc/services.inc');

function guard_cache($ok, $why) {
    if (!$ok) {
        fwrite(STDERR, "Cache route: ".$why."\n");
        exit(1);
    }
}
[$script,$op,$source,$dest,$iface,$gateway,$anchor,$tag] = $argv;
guard_cache(in_array($op,['open','close','expire'],true), 'mode');
guard_cache(filter_var($source,FILTER_VALIDATE_IP,FILTER_FLAG_IPV4)
    && filter_var($dest,FILTER_VALIDATE_IP,FILTER_FLAG_IPV4|FILTER_FLAG_NO_PRIV_RANGE|FILTER_FLAG_NO_RES_RANGE)
    && preg_match('/^[a-f0-9]{16}$/D',$tag), 'identity');
if ($op === 'expire') sleep(840);
$lock=fopen('/var/run/ansible-artifact.lock','ce');
guard_cache($lock && flock($lock,LOCK_EX|LOCK_NB), 'another transaction');
config_read_file(false,false);
$rev=hash_file('sha256','/conf/config.xml');
$rules=config_get_path('filter/rule',[]);
$names=["Ansible download $tag VPN","Ansible download $tag block"];
$mine=fn($r)=>in_array($r['descr']??'',$names,true);
$prior=array_values(array_filter($rules,$mine));
if ($op === 'open') {
    guard_cache(!$prior,'lease already active');
    $anchors=array_keys(array_filter($rules,fn($r)=>($r['descr']??'')===$anchor && ($r['interface']??'')===$iface));
    guard_cache(count($anchors)===1 && in_array($gateway,array_column(config_get_path('gateways/gateway_item',[]),'name'),true),'missing anchor/gateway');
    $via=array_column(config_get_path('gateways/gateway_item',[]),'gateway','name')[$gateway]??'';
    guard_cache(filter_var($via,FILTER_VALIDATE_IP,FILTER_FLAG_IPV4),'VPN next hop');
    $base=['interface'=>$iface,'ipprotocol'=>'inet','protocol'=>'tcp',
           'source'=>['address'=>"$source/32"],'destination'=>['address'=>"$dest/32",'port'=>'443']];
    $tracker=time();
    $used=array_column($rules,'tracker');
    while(in_array($tracker,$used)||in_array($tracker+1,$used)) $tracker+=2;
    $new=[
      $base+['type'=>'pass','descr'=>$names[0],'gateway'=>$gateway,'tracker'=>(string)$tracker],
      $base+['type'=>'block','descr'=>$names[1],'tracker'=>(string)($tracker+1)]
    ];
    array_splice($rules,$anchors[0],0,$new);
    $args=array_map('escapeshellarg',[$script,'expire',$source,$dest,$iface,$gateway,$anchor,$tag]);
    exec('/usr/sbin/daemon -f /usr/local/bin/php '.implode(' ',$args),$out,$rc);
    guard_cache($rc===0,'expiry timer');
} else {
    if (!$prior) { echo "absent\n"; exit(0); }
    foreach($prior as $r) guard_cache(($r['source']['address']??'')==="$source/32"
        && ($r['destination']['address']??'')==="$dest/32" && ($r['destination']['port']??'')==='443','lease drift');
    $rules=array_values(array_filter($rules,fn($r)=>!$mine($r)));
}
guard_cache($rev===hash_file('sha256','/conf/config.xml'),'concurrent edit');
config_set_path('filter/rule',$rules);
write_config("Ansible $op temporary VPN download $tag");
$ok=filter_configure_sync(false)===0;
exec('/sbin/pfctl -sr 2>/dev/null',$lines,$rc);
$ours=array_values(array_filter($lines,fn($l)=>str_contains($l,"Ansible download $tag ")));
if ($op==='open') {
    guard_cache($ok && $rc===0 && count($ours)===2 && str_starts_with($ours[0],'pass in quick')
        && str_contains($ours[0],'route-to (') && str_contains($ours[0]," $via)")
        && str_starts_with($ours[1],'block') && str_contains($ours[0],$source)
        && str_contains($ours[0],$dest),'active route or block missing');
} else guard_cache($ok && $rc===0 && !$ours,'release failure');
echo "changed\n";
