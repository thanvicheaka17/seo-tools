#!/bin/bash
# Runs the API, frontend and nginx together; if one stops, the container exits
# so Render restarts it.
set -e

mkdir -p /app/data/uploads
export PUBLIC_APP_URL="${PUBLIC_APP_URL:-$RENDER_EXTERNAL_URL}"
sed "s/__PORT__/${PORT:-10000}/" /etc/nginx/app.conf.template > /etc/nginx/conf.d/default.conf

trap 'kill $(jobs -p) 2>/dev/null; wait; exit 0' TERM INT

uvicorn app.main:app --host 127.0.0.1 --port 9001 &
(cd frontend && NODE_ENV=production HOST=127.0.0.1 PORT=3001 \
  exec node node_modules/@react-router/serve/bin.js ./build/server/index.js) &

# Open the public port only once the API answers, so deploys go live when ready.
until curl -fs -o /dev/null http://127.0.0.1:9001/health; do
  [ "$(jobs -pr | wc -l)" -eq 2 ] || { echo "API or frontend failed to start"; exit 1; }
  sleep 1
done
nginx -g 'daemon off;' &

wait -n || true
echo "A process stopped; exiting"
kill $(jobs -p) 2>/dev/null || true
exit 1
