#!/usr/bin/env bash
# Pull the latest code from GitHub, test it, restart the bot. Rolls back if anything fails.
#   sudo /opt/gcbot/deploy/update.sh            # main
#   sudo /opt/gcbot/deploy/update.sh my-branch  # any other branch
set -euo pipefail

APP=/opt/gcbot
DATA=/var/lib/gcbot
BRANCH=${1:-main}

[ "$(id -u)" -eq 0 ] || { echo "Run with sudo"; exit 1; }
as_bot() { sudo -u gcbot -H "$@"; }
cd "$APP"

OLD=$(as_bot git rev-parse HEAD)
as_bot git fetch --quiet origin "$BRANCH"
NEW=$(as_bot git rev-parse "origin/$BRANCH")
if [ "$OLD" = "$NEW" ]; then
  echo "Already up to date (${OLD:0:7})"
  exit 0
fi

install_rev() {
  as_bot git checkout --quiet --force -B "$BRANCH" "$1"
  as_bot .venv/bin/pip install --quiet -e ".[test]"
}
rollback() {
  echo "✗ $1, rolling back to ${OLD:0:7}"
  install_rev "$OLD"
  systemctl restart gcbot
  exit 1
}

STAMP=$(date +%F-%H%M)
mkdir -p "$DATA/backups"
for f in "$DATA"/scores-*.json; do
  [ -e "$f" ] && cp -p "$f" "$DATA/backups/pre-update-$STAMP-$(basename "$f")"
done
chown -R gcbot:gcbot "$DATA/backups"

echo "Updating ${OLD:0:7} → ${NEW:0:7}"
as_bot git log --oneline "$OLD..$NEW" | head -20 || true

install_rev "$NEW"
as_bot .venv/bin/python -m pytest -q || rollback "tests failed"
install -m 644 "$APP/deploy/gcbot.service" /etc/systemd/system/gcbot.service
systemctl daemon-reload
systemctl restart gcbot
sleep 10
systemctl is-active --quiet gcbot || rollback "the bot didn't start"
echo "✓ Updated to ${NEW:0:7}"
