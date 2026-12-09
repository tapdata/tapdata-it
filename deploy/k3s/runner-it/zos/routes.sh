#!/bin/sh
set -eu
case "$reason" in
  connect|reconnect)
    ip link set "$TUNDEV" mtu "${INTERNAL_IP4_MTU:-1300}" up
    ip addr replace "$INTERNAL_IP4_ADDRESS/32" dev "$TUNDEV"
    ip route replace "$(cat /run/vpn/host)/32" dev "$TUNDEV"
    ;;
esac
