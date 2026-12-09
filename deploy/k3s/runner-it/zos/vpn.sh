#!/bin/sh
set -eu
# The runner publishes its lease host atomically. Pin it across reconnects.
umask 077
while [ ! -f /signal/endpoint ]; do sleep 1; done
[ ! -L /signal/endpoint ] || exit 1
IFS= read -r host < /signal/endpoint
case "$host" in
  172.19.9.[1-9]|172.19.9.[1-9][0-9]|172.19.9.1[0-9][0-9]|172.19.9.2[0-4][0-9]|172.19.9.25[0-4]) ;;
  *) echo "Invalid z/OS VPN destination" >&2; exit 1 ;;
esac
printf '%s\n' "$host" > /run/vpn/host
openssl pkcs12 -legacy -in /vpn/client.p12 -passin file:/vpn/passphrase \
  -clcerts -nodes -out /run/vpn/client.pem
exec openconnect --protocol=anyconnect --user=jarad --non-inter --no-dtls \
  --certificate=/run/vpn/client.pem --interface=zosvpn0 \
  --script=/scripts/routes.sh vpn.dfw.ibm.com
