#!/usr/bin/env bash
# =============================================================================
# Finance Tracker - No-VPN HTTPS Setup (Caddy + sslip.io + App Password)
# Run on your GCP VM:
#   sudo bash /opt/finance-tracker/deploy/setup_https.sh
# =============================================================================
set -e

if [ "$EUID" -ne 0 ]; then
  echo "[Error] Please run as root: sudo bash $0"
  exit 1
fi

INSTALL_DIR="/opt/finance-tracker"
ENV_FILE="${INSTALL_DIR}/.env"

echo "============================================================================="
echo "  Finance Tracker - Setting up No-VPN HTTPS Access"
echo "============================================================================="

# 1. Detect Public IP
PUBLIC_IP=$(curl -s --max-time 5 https://api.ipify.org || true)
if [ -z "$PUBLIC_IP" ]; then
    read -rp "Enter your VM's External IP address: " PUBLIC_IP
fi

DASHED_IP="${PUBLIC_IP//./-}"
DOMAIN="${DASHED_IP}.sslip.io"
echo "[1/4] Detected Public IP: ${PUBLIC_IP}"
echo "      -> HTTPS Domain:  https://${DOMAIN}"

# 2. Configure App Password in .env
APP_PW="${1:-}"
if [ -z "$APP_PW" ]; then
    echo ""
    echo "[2/4] Set a Password or PIN to protect your Finance Tracker:"
    while [ -z "$APP_PW" ]; do
        read -rsp "      Enter App Password/PIN: " APP_PW
        echo ""
    done
fi

cat > "${ENV_FILE}" <<EOF
DB_PATH=${INSTALL_DIR}/data/finance.db
BACKUP_DIR=${INSTALL_DIR}/data/backups
MAX_BACKUPS=30
APP_PASSWORD=${APP_PW}
EOF
chmod 600 "${ENV_FILE}"
echo "      -> Saved configuration to ${ENV_FILE}"

# 3. Install Caddy (Automatic Let's Encrypt HTTPS)
echo "[3/4] Installing Caddy web server..."
if ! command -v caddy &> /dev/null; then
    apt-get update -y
    apt-get install -y debian-keyring debian-archive-keyring apt-transport-https curl gnupg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/gpg.key' | gpg --dearmor --yes -o /usr/share/keyrings/caddy-stable-archive-keyring.gpg
    curl -1sLf 'https://dl.cloudsmith.io/public/caddy/stable/debian.deb.txt' | tee /etc/apt/sources.list.d/caddy-stable.list > /dev/null
    apt-get update -y
    apt-get install -y caddy
fi

# Configure Caddyfile
cat > /etc/caddy/Caddyfile <<EOF
${DOMAIN} {
    reverse_proxy 127.0.0.1:8501
}
EOF

# Allow ports 80/443 if ufw is active
if command -v ufw &> /dev/null && ufw status | grep -q "Status: active"; then
    ufw allow 80/tcp
    ufw allow 443/tcp
fi

# 4. Restart Services
echo "[4/4] Restarting Caddy and Finance Tracker..."
systemctl enable caddy
systemctl restart caddy
systemctl restart finance-tracker

echo ""
echo "============================================================================="
echo "  HTTPS SETUP COMPLETE!"
echo "============================================================================="
echo ""
echo "  Open this URL on your Phone or MacBook (NO VPN needed):"
echo "  -> https://${DOMAIN}"
echo ""
echo "  NOTE: Make sure 'Allow HTTP traffic' and 'Allow HTTPS traffic'"
echo "  are checked on your VM in Google Cloud Console -> VM instances -> Edit."
echo "============================================================================="
