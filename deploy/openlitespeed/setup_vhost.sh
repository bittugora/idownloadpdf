#!/usr/bin/env bash
# Register idownloadpdf.com as its OWN OpenLiteSpeed virtual host (separate from
# Example and openlovepdf.com) so multiple projects/domains live on the same VPS.
# Idempotent. Usage (as root on the VPS): bash deploy/openlitespeed/setup_vhost.sh
set -euo pipefail

DOMAIN="idownloadpdf.com"
VH_ROOT="/usr/local/lsws/${DOMAIN}"
HTTPD="/usr/local/lsws/conf/httpd_config.conf"
VHCONF_DIR="/usr/local/lsws/conf/vhosts/${DOMAIN}"
CERT_FILE="/etc/letsencrypt/live/${DOMAIN}/fullchain.pem"
KEY_FILE="/etc/letsencrypt/live/${DOMAIN}/privkey.pem"
SRC_DIR="$(cd "$(dirname "$0")" && pwd)"

cp -a "$HTTPD" "${HTTPD}.bak.$(date +%s)"

# 1. vhost config (strip vhssl block if cert does not exist yet so OLS starts cleanly for ACME HTTP-01)
mkdir -p "$VHCONF_DIR" "$VH_ROOT/html/.well-known/acme-challenge" "$VH_ROOT/logs" "$VH_ROOT/home"
if [ -f "$CERT_FILE" ] && [ -f "$KEY_FILE" ]; then
  install -m 750 -o lsadm -g nogroup "$SRC_DIR/vhconf.conf" "$VHCONF_DIR/vhconf.conf"
  echo "Installed full vhconf.conf with vhssl."
else
  TMP_VH="$(mktemp)"
  python3 - "$SRC_DIR/vhconf.conf" "$TMP_VH" <<'PY'
import re, sys
src, dst = sys.argv[1], sys.argv[2]
text = open(src).read()
# Strip vhssl block and disable HTTP->HTTPS redirects until the certificate exists
text = re.sub(r"\nvhssl\s*\{[^}]*\}\s*$", "\n", text)
text = re.sub(
    r"(rewrite\s*\{\s*\n\s*enable\s+)1",
    r"\g<1>0",
    text,
)
open(dst, "w").write(text)
PY
  install -m 750 -o lsadm -g nogroup "$TMP_VH" "$VHCONF_DIR/vhconf.conf"
  rm -f "$TMP_VH"
  echo "Installed HTTP-only vhconf.conf (certificate not present yet)."
fi
chown lsadm:nogroup "$VHCONF_DIR"

# 2. virtualhost block in httpd_config.conf
if ! grep -q "^virtualhost ${DOMAIN}" "$HTTPD"; then
  cat >> "$HTTPD" <<EOF

virtualhost ${DOMAIN} {
    vhRoot                   ${VH_ROOT}
    configFile               conf/vhosts/${DOMAIN}/vhconf.conf
    allowSymbolLink          1
    enableScript             1
    restrained               1
    setUIDMode               0
}
EOF
fi

# 3. listener mappings: domain -> its own vhost; do NOT touch other vhosts (Example, openlovepdf.com)
python3 - "$HTTPD" "$DOMAIN" <<'PY'
import re, sys
path, domain = sys.argv[1], sys.argv[2]
text = open(path).read()
names = {domain, "www." + domain}

def fix_listener(m):
    block = m.group(0)
    lines = []
    for line in block.splitlines():
        mm = re.match(r"(\s*map\s+)(\S+)\s+(.*)$", line)
        if mm:
            vh = mm.group(2)
            hosts = [h.strip() for h in mm.group(3).split(",") if h.strip()]
            if vh == domain:
                continue  # re-added below
            hosts = [h for h in hosts if h not in names]
            if not hosts:
                continue
            line = f"{mm.group(1)}{vh} {', '.join(hosts)}"
        lines.append(line)
    lines.insert(len(lines) - 1, f"    map                      {domain} {domain}, www.{domain}")
    return "\n".join(lines)

text = re.sub(r"^listener\s+\S+\s*\{.*?^\}", fix_listener, text, flags=re.S | re.M)
open(path, "w").write(text)
PY

# 4. certbot renewals use this vhost's webroot and restart OpenLiteSpeed
RENEW="/etc/letsencrypt/renewal/${DOMAIN}.conf"
if [ -f "$RENEW" ]; then
  grep -q "^renew_hook\|^post_hook" "$RENEW" || \
    sed -i "/^\[renewalparams\]/a post_hook = /usr/local/lsws/bin/lswsctrl restart" "$RENEW"
fi

chown -R nobody:nogroup "$VH_ROOT"
/usr/local/lsws/bin/lswsctrl restart
echo "OpenLiteSpeed vhost for ${DOMAIN} configured."
