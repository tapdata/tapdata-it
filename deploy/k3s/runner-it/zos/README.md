# Db2 for z/OS integration runner

The enterprise connector matrix sends only db2z to the repository-scoped
`tapdata-it-zos` runner. The CronJob keeps one single-job runner available.
After checkout, the z/OS job wakes the VPN sidecar and probes both ports from its own connection fixture.
The sidecar installs a host route for 172.19.9.249 inside the Pod and leaves
DNS and the default route alone. DDF uses TCP 5045. The legacy Raw fixture uses 9443 and the Direct RBA Reader fixture uses 9444.
Kubernetes stops the sidecar when the runner exits and removes the completed Job
after five minutes. The next runner gets a new Pod and network namespace.

Build the sidecar from the included Dockerfile and import
`docker.io/local/zos-it-vpn:1` into k3s containerd on tapserver193 before applying
`kubectl apply -k deploy/k3s/runner-it/zos`. The runner reuses the existing IT
runner image, Maven seed, Nexus trust and registration credential. Mount the IBM
client certificate bundle and its password as keys `client.p12` and `passphrase`
of the `zos-it-vpn` Secret in namespace `tapdata-it`. Only the VPN sidecar
mounts that Secret. Renew the certificate before it expires.

The test runner reads the OAuth client pair from the dedicated `zos-it-reader`
Secret (keys `readerClientId` and `readerClientSecret`). The runner reads
the JDBC password from key `password` in Secret `zos-it-jdbc`. Before applying the runner manifests, create this Secret from a file containing the password without a trailing newline.

```sh
kubectl -n tapdata-it create secret generic zos-it-jdbc --from-file=password=/secure/path/jdbc-password
```

Configure the dbforge Helm value `lease.db2zEndpointMaxTtlMinutes: 180` (or set `DBFORGE_DB2Z_ENDPOINT_MAX_TTL=180m` on the server) before enabling the three-hour z/OS job.
