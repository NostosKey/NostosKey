# Paired browser clients

This opt-in profile is for disposable synthetic installations only. The existing workspace and browser vault keep their signed-in cookie check. The extension cannot use that cookie. A separate Caddy listener requires a trusted device certificate before forwarding a small set of requests to the same personal vault. The vault still checks its own credentials and MFA. A workspace sign-out does not revoke a certificate or lock a synced client.

## Run the isolated check

Use an offline checkout with the pinned SDK, Caddy and Vaultwarden images, and the browser test image. Supply the preserved OSS Chrome 2026.11.2 archive outside Git.

```sh
./tests/clients.sh /absolute/path/to/oss-dist-chrome-2026.11.2.zip
```

All containers share one network namespace with no external interface. No ports are published. The test generates temporary TLS material and disposable accounts. A fixture-only registration listener seeds the vault. The client listener requires a signed certificate. The web listener uses the Studio routes and a synthetic workspace authorization responder. The browser ignores the disposable server certificate only inside the networkless test. Never apply those browser flags to a real profile.

## Separate lab setup

1. Use a fresh project and dedicated test devices. Keep the existing public proxy pointed only at the original edge. Never add a proxy route to the client service or expose the vault port.
2. In an absolute directory outside the checkout, place only a trusted **server.crt** chain for the client hostname, **server.key**, and **device-ca.crt**. Make these readable by the client service UID 10001. Use a dedicated test CA and short-lived client certificates. Keep its signing key offline and each device key on that device. Never use a general corporate or public CA to admit devices.
3. Set `CLIENT_PAIR_DIR` to that directory, `CLIENT_HOST` to the certificate hostname without scheme or port, and retain the existing deployment variables. From the build root, use the same project name and project directory as the isolated installation. Add the overlay after the base file.

```sh
client_compose() {
  docker compose -p "${LAB_PROJECT:?use the existing isolated project}" \
    --project-directory "$PWD" -f studio/compose.yaml -f studio/clients.yaml "$@"
}
client_compose config --quiet
client_compose up -d --no-deps --pull never clients
```

4. The client listener has its own ingress bridge with IPv4 masquerading disabled. This is not a host firewall. Keep the installation on an isolated test host. Access port 19443 on host loopback through an authenticated test tunnel. Resolve the client hostname only on the test device to the local tunnel endpoint. Configure the browser to present the dedicated device identity to that hostname. Require valid TLS on both ends. Verify an unpaired request fails before entering synthetic data. If a browser cannot present a certificate for extension requests, stop here.
5. In the extension choose **Self-hosted**, enter `https://<client-hostname>:19443`, and use the synthetic personal vault credentials. Sign in, sync and use Ctrl+Shift+L on a matching test site. Edit and create items in the web vault. Client writes, icons, attachments, push, administrative endpoints and registration are outside this profile.

## Stop and revoke

Run `client_compose stop clients` to close access. For a lost device, keep the listener stopped, replace the dedicated trust root, reissue certificates to retained devices and recreate the listener. Revoke personal vault sessions independently. A certificate authenticates a device to the gateway and is not tied to workspace membership. Removing a device cannot erase a previously synced local cache. No automatic device revocation, production enrollment or native handset support is claimed.
