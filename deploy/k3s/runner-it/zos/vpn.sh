#!/bin/sh
set -eu
# Wait until GitHub assigns a job before opening the IBM session.
while [ ! -e /signal/connect ]; do sleep 1; done
umask 077
openssl pkcs12 -legacy -in /vpn/client.p12 -passin file:/vpn/passphrase \
  -clcerts -nodes -out /run/vpn/client.pem
exec openconnect --protocol=anyconnect --user=jarad --non-inter --no-dtls \
  --certificate=/run/vpn/client.pem --interface=zosvpn0 \
  --script=/scripts/routes.sh vpn.dfw.ibm.com
