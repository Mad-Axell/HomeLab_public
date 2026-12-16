#!/bin/sh
set -eu

awk -v expected="$IMMICH_VERIFIED_CIFS_SOURCE" '
    $5 == "/data" {
        for (i=7; i<NF; i++) {
            if ($i == "-" && $(i+1) == "cifs" && $(i+2) == expected &&
                $6 ~ /(^|,)rw(,|$)/) {
                verified=1
            }
        }
    }
    END { exit !verified }
' /proc/self/mountinfo
IFS= read -r storage_id < /data/.homelab-storage-id
test "$storage_id" = "$IMMICH_VERIFIED_STORAGE_ID"
exec /bin/bash -c "$1"
