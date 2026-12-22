#!/bin/sh
# Chạy tại thư mục gốc MMT hoặc từ terminal của VS Code.
set -eu
cd "$(dirname "$0")/.."
lima=
action=${1:-up}
case "$action" in
  up|rebuild|ps|logs|network|down) ;;
  *) echo "Cách dùng: $0 [up|rebuild|ps|logs|network|down]" >&2; exit 2 ;;
esac

# Hai liên kết này chỉ có trên Mac đang dùng máy ảo Lima riêng cho MMT.
if [ -x .runtime/lima/bin/limactl ] && [ -d .runtime/lima-home/mmt ]; then
  lima="$(cd .runtime/lima && pwd -P)/bin/limactl"
  LIMA_HOME=$(cd .runtime/lima-home && pwd -P)
  export LIMA_HOME
  if [ "$("$lima" list mmt --format '{{.Status}}')" != Running ]; then
    case "$action" in
      up|rebuild) "$lima" start --tty=false mmt ;;
      *) echo "Máy ảo mmt đang dừng."; exit 0 ;;
    esac
  fi
  compose() { "$lima" shell --workdir "$PWD" mmt -- sudo docker compose "$@"; }
elif command -v docker >/dev/null 2>&1; then
  compose() { docker compose "$@"; }
else
  echo "Cần mở Docker Desktop hoặc cài Docker Engine và Compose." >&2
  exit 1
fi

case "$action" in
  up|rebuild)
    if [ "$action" = rebuild ]; then
      compose up --build -d --wait
    else
      compose up -d --wait
    fi
    if command -v curl >/dev/null 2>&1; then
      curl -fsS --retry 10 --retry-connrefused --retry-delay 1 --max-time 5 \
        http://127.0.0.1:8080/api/health >/dev/null
    fi
    echo "YOLO Lab đang chạy tại http://127.0.0.1:8080"
    ;;
  ps) compose ps ;;
  logs) compose logs --tail 60 ;;
  network)
    compose ps
    echo "DNS bên trong frontend"
    compose exec -T frontend getent hosts backend
    echo "Phản hồi từ http://backend:8000/api/health"
    compose exec -T frontend wget -qO- http://backend:8000/api/health
    echo
    ;;
  down)
    compose down
    if [ -n "$lima" ]; then "$lima" stop mmt; fi
    ;;
esac
