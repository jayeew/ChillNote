#!/usr/bin/env bash
set -eu
cd "$(dirname "$0")/.."
dir="$PWD/.runtime"
mkdir -p "$dir/logs"
if [[ ! -f .env ]]; then
  cp .env.example .env
  chmod 600 .env
  python3 - <<'PY'
import secrets,pathlib
p=pathlib.Path('.env')
p.write_text(p.read_text().replace('ADMIN_TOKEN=\n','ADMIN_TOKEN='+secrets.token_hex(32)+'\n'))
PY
fi
if [[ ! -x .venv/bin/uvicorn ]]; then
  python3 -m venv .venv
  .venv/bin/pip install -r backend/requirements.txt
fi
if rg -q '127.0.0.1:13316/chillnote' .env && ! (echo >/dev/tcp/127.0.0.1/13316) 2>/dev/null; then
  root="$dir/mysql"
  LD_LIBRARY_PATH="$root/usr/lib/x86_64-linux-gnu" "$root/usr/sbin/mysqld" --no-defaults --basedir="$root/usr" --datadir="$PWD/data/mysql" --bind-address=127.0.0.1 --port=13316 --mysqlx=0 --secure-file-priv=NULL --socket="$dir/mysql.sock" --pid-file="$dir/mysql.pid" --log-error="$dir/logs/mysql.log" --daemonize
fi
.venv/bin/alembic upgrade head
.venv/bin/python - <<'PY'
from backend.db import engine,select,words
from backend.importer import run
with engine.connect() as c: empty=c.execute(select(words.c.id).limit(1)).scalar() is None
if empty:run()
PY
for app in miniapp admin; do
  if [[ ! -d "$app/node_modules" ]]; then (cd "$app" && npm ci); fi
done
start() {
  local port="$1" name="$2" folder="$3"
  shift 3
  if ! (echo >/dev/tcp/127.0.0.1/"$port") 2>/dev/null; then
    if systemctl --user show-environment >/dev/null 2>&1; then
      systemd-run --user --collect --unit="chillnote-$name" --working-directory="$(realpath "$folder")" --setenv="PATH=$PATH" "$(cd "$folder" && realpath "$(command -v "$1")")" "${@:2}"
    else
      (cd "$folder" && nohup "$@" >"$dir/logs/$name.log" 2>&1 </dev/null &)
    fi
  fi
}
start 8173 api . .venv/bin/uvicorn backend.api:app --port 8173
start 4173 miniapp miniapp npm run dev
start 4174 admin admin npm run dev
echo "小程序浏览器预览 http://localhost:4173/preview.html   管理端 http://localhost:4174/"
