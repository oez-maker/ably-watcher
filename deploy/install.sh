#!/usr/bin/env bash
# Ubuntu(예: Oracle Cloud / AWS) 첫 설치 스크립트
# 사용: git clone <repo> ~/ably-watcher && cd ~/ably-watcher && bash deploy/install.sh
set -euo pipefail

APP_DIR="/home/ubuntu/ably-watcher"

if [ "$(pwd)" != "$APP_DIR" ]; then
  echo "현재 디렉토리: $(pwd)"
  echo "이 스크립트는 $APP_DIR 에서 실행하세요. (git clone 후 cd)"
  exit 1
fi

echo "[1/6] APT 패키지 설치"
sudo apt-get update -y
sudo apt-get install -y python3 python3-venv python3-pip

echo "[2/6] venv 생성 + 의존성 설치"
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

echo "[3/6] 디렉토리 준비"
mkdir -p data logs

echo "[4/6] .env 확인"
if [ ! -f .env ]; then
  cp .env.example .env
  echo ">>> .env 파일이 생성됐습니다. ABLY_EMAIL, ABLY_PASSWORD, ABLY_TELEGRAM_* 값을 채워주세요."
  echo ">>> 작성 후 다시 install.sh 를 실행하거나 [5/6] 단계부터 수동으로 진행하세요."
  exit 0
fi

echo "[5/6] systemd 워처 서비스 등록"
sudo cp deploy/ably-watcher.service /etc/systemd/system/ably-watcher.service
sudo systemctl daemon-reload
sudo systemctl enable --now ably-watcher

echo "[6/6] 자동 업데이트 (systemd timer) 등록"
# 5분마다 git pull → 변경 있으면 워처 자동 재시작
sudo cp deploy/ably-watcher-updater.service /etc/systemd/system/
sudo cp deploy/ably-watcher-updater.timer   /etc/systemd/system/
# 업데이터(ubuntu 권한)가 워처 재시작할 수 있도록 sudoers 드롭인 등록
SUDOERS_FILE=/etc/sudoers.d/ably-watcher
echo 'ubuntu ALL=(root) NOPASSWD: /bin/systemctl restart ably-watcher, /bin/systemctl restart ably-watcher.service' \
  | sudo tee "$SUDOERS_FILE" >/dev/null
sudo chmod 0440 "$SUDOERS_FILE"
sudo systemctl daemon-reload
sudo systemctl enable --now ably-watcher-updater.timer

echo
echo "완료! 상태 확인:"
echo "  sudo systemctl status ably-watcher"
echo "  sudo systemctl list-timers ably-watcher-updater.timer"
echo "  tail -f $APP_DIR/logs/ably_watcher.log"
echo "  tail -f $APP_DIR/logs/auto-update.log"
