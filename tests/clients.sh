#!/bin/bash
# Everything shares a disposable network namespace with only loopback.
set -euo pipefail
cd "$(dirname "$0")/.."
python3 lab/prepare_sdk.py --verify
archive=${1:?Supply the preserved OSS Chrome 2026.11.2 archive}
echo "cc2b928a0eb132266b60f495a672e3f3e46b5900b0033ce13546beb49004c28d  $archive" | sha256sum -c -
tmp=$(mktemp -d /dev/shm/nk-clients.XXXXXXXX)
ext=$(mktemp -d)
ids=()
cleanup() {
  for id in "${ids[@]}"; do docker rm -fv "$id" >/dev/null 2>&1 || true; done
  rm -rf -- "$tmp" "$ext"
}
trap cleanup EXIT
unzip -qo "$archive" -d "$ext"
mkdir "$tmp"/{pair,device,edge}
(
 cd "$tmp"
 openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=DeviceCA -keyout ca.key -out pair/device-ca.crt 2>/dev/null
 openssl req -new -newkey rsa:2048 -nodes -subj /CN=Fixture -keyout device/client.key -out device/request 2>/dev/null
 openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=Untrusted -keyout device/other.key -out device/other.crt 2>/dev/null
 echo extendedKeyUsage=clientAuth >usage
 openssl x509 -req -in device/request -CA pair/device-ca.crt -CAkey ca.key -CAcreateserial -days 1 -extfile usage -out device/client.crt 2>/dev/null
 openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=localhost -addext 'subjectAltName=DNS:localhost,DNS:orbit.test,DNS:other.test,IP:127.0.0.1' -keyout pair/server.key -out pair/server.crt 2>/dev/null
)
cp studio/source.caddy studio/clients.caddy "$tmp/edge/"
sed 's/vault:8080/127.0.0.1:8080/' studio/clients.gateway >"$tmp/edge/Caddyfile"
cat >>"$tmp/edge/Caddyfile" <<'EOF'
https://127.0.0.1:8443 {
 tls /pair/server.crt /pair/server.key
 reverse_proxy 127.0.0.1:8080
}
http://127.0.0.1:8000 {
 @grant {
  path /check
  header Cookie "lab=paired"
 }
 respond @grant 204
 respond 403
}
https://orbit.test:9090, https://other.test:9090 {
 tls /pair/server.crt /pair/server.key
 header Content-Type text/html
 respond "<form><input autocomplete=username id=user><input type=password autocomplete=current-password id=pass><button>Log in</button></form>"
}
EOF
# Exercise the real browser gateway with a disposable /check responder.
sed -n '/^http:.*VAULT_HOST/,$p' studio/Caddyfile | sed '1c\
https://127.0.0.1:8444 {\
 tls /pair/server.crt /pair/server.key
s/vault:8080/127.0.0.1:8080/g
s/workspace:8000/127.0.0.1:8000/g' >>"$tmp/edge/Caddyfile"
image=$(awk '/image: vaultwarden@|image: vaultwarden\/server@/{print $2}' studio/compose.yaml)
edge=$(awk '/image: caddy@/{print $2}' studio/clients.yaml)
browser=${NK_TEST_BROWSER:-$(sed -n 's/^BROWSER = "\(.*\)"/\1/p' nostoskey)}
id=$(docker run --network none --pull=never --rm -d --log-driver none --tmpfs /data:mode=0700 \
  -e ROCKET_PORT=8080 -e DOMAIN=https://127.0.0.1:8443 -e DISABLE_ICON_DOWNLOAD=true -e SIGNUPS_ALLOWED=true \
  -v "$PWD/web/items:/web-vault/nk:ro" -v "$PWD/web/style.css:/web-vault/base.css:ro" "$image")
ids+=("$id")
proxy=$(docker run --rm --pull=never -d --network "container:$id" --tmpfs /config --tmpfs /data \
 -e CLIENT_HOST=localhost -e VAULT_HOST=127.0.0.1:8443 -v "$tmp/edge:/etc/caddy:ro" -v "$tmp/pair:/pair:ro" "$edge")
ids+=("$proxy")
docker exec "$proxy" caddy validate --config /etc/caddy/Caddyfile >/dev/null
for i in {1..50};do
 if docker exec "$id" curl -fs http://127.0.0.1:8080/alive >/dev/null;then break;fi
 sleep .25
done
echo "127.0.0.1 localhost orbit.test other.test" >"$tmp/hosts"
docker run --rm --pull=never --network "container:$id" --log-driver none --read-only --security-opt=no-new-privileges \
   -v "$tmp/hosts:/etc/hosts:ro" --tmpfs /tmp:mode=1777 --shm-size=256m -e HOME=/tmp -v "$PWD/tests:/tests:ro" -v "$ext:/ext:ro" \
  -v "$tmp/device:/device:ro" -v "$tmp/pair/server.crt:/server.crt:ro" "$browser" timeout -k 2 290 xvfb-run -a python -Bu /tests/clients.py
