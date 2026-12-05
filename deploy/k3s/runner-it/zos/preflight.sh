#!/bin/bash
set -eu
touch /signal/connect
for attempt in {1..45}; do
  if timeout 3 bash -c 'exec 3<>/dev/tcp/172.19.9.250/5045' 2>/dev/null &&
     timeout 3 bash -c 'exec 3<>/dev/tcp/172.19.9.250/9443' 2>/dev/null; then
    echo 'Reached z/OS DDF (5045) and CDC Manager (9443) through the job VPN'
    exit 0
  fi
  sleep 1
done
echo 'Could not reach both z/OS endpoints on 172.19.9.250' >&2
exit 1
