#!/usr/bin/env bash
# origin/main 에 새 커밋 있으면 git pull + requirements 갱신 + 워처 재시작
# systemd timer 에서 5분마다 호출됨 (ably-watcher-updater.timer)
set -euo pipefail

cd "$(dirname "$0")/.."
ROOT="$(pwd)"
LOG="$ROOT/logs/auto-update.log"
mkdir -p "$ROOT/logs"
exec >> "$LOG" 2>&1

TS() { date '+%Y-%m-%d %H:%M:%S'; }

OLD=$(git rev-parse HEAD)
if ! git fetch origin main --quiet; then
  echo "[$(TS)] git fetch failed (network?)"
  exit 1
fi
NEW=$(git rev-parse origin/main)

if [ "$OLD" = "$NEW" ]; then
  exit 0
fi

echo "[$(TS)] Update detected: ${OLD:0:7} -> ${NEW:0:7}"

if ! git pull --ff-only --quiet origin main; then
  echo "[$(TS)] git pull --ff-only failed (non-FF? local changes?). Skipping."
  exit 1
fi

# requirements.txt 변경시 의존성 재설치
if git diff --name-only "$OLD" "$NEW" | grep -q "^requirements.txt$"; then
  echo "[$(TS)] requirements.txt changed -- reinstalling..."
  "$ROOT/.venv/bin/pip" install -r requirements.txt --quiet
fi

echo "[$(TS)] Restarting ably-watcher.service ..."
sudo /bin/systemctl restart ably-watcher
echo "[$(TS)] Restart done."
