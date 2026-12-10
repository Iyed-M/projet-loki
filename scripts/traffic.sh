#!/usr/bin/env bash
# Sends fake traffic to the app so the dashboard has something to show.
# Usage: scripts/traffic.sh [url] [seconds]
URL="${1:-http://localhost:8088}"
DURATION="${2:-60}"
END=$((SECONDS + DURATION))

echo "Sending traffic to $URL for $DURATION seconds..."
while [ $SECONDS -lt $END ]; do
  r=$((RANDOM % 100))
  if   [ $r -lt 30 ]; then curl -s -o /dev/null "$URL/greeting?name=user$r"
  elif [ $r -lt 50 ]; then curl -s -o /dev/null "$URL/addition?a=$r&b=3"
  elif [ $r -lt 65 ]; then curl -s -o /dev/null "$URL/items"
  elif [ $r -lt 80 ]; then curl -s -o /dev/null "$URL/slow" &                       # slow endpoint
  elif [ $r -lt 87 ]; then curl -s -o /dev/null -X POST "$URL/divide" \
                            -H 'Content-Type: application/json' -d '{"a":1,"b":0}'  # 400
  elif [ $r -lt 94 ]; then curl -s -o /dev/null -X DELETE "$URL/remove/999"         # 404
  elif [ $r -lt 97 ]; then curl -s -o /dev/null "$URL/fail"                         # 500
  else                     curl -s -o /dev/null "$URL/secure" -H 'api-key: wrong'   # 401
  fi
  sleep 0.1
done
wait
echo "Done."
