#!/bin/sh
# In demo mode (REDFLAG_DEMO=true, the default in compose.yaml), score the demo tickets into the
# decision log in shadow mode before the server starts, so the review page has decisions at once.
# A ticket history is decided once, so a restart finds them logged and scores nothing again.
set -eu

if [ "${REDFLAG_DEMO:-false}" = "true" ]; then
  made_token=no
  if [ -z "${REDFLAG_REVIEW_TOKEN:-}" ]; then
    REDFLAG_REVIEW_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(18))')"
    export REDFLAG_REVIEW_TOKEN
    made_token=yes
  fi
  echo "redflag demo: scoring ${REDFLAG_DEMO_TICKETS} in shadow mode into ${REDFLAG_DATABASE}"
  redflag run "$REDFLAG_DEMO_TICKETS" --shadow --db "$REDFLAG_DATABASE" > /tmp/demo-run.txt
  tail -n 1 /tmp/demo-run.txt
  echo "======================================================================"
  echo "  redflag demo: the review page is at ${REDFLAG_PUBLIC_URL:-http://localhost:8000}/review"
  if [ "$made_token" = yes ]; then
    echo "  review token, DEMO ONLY, made up for this run: ${REDFLAG_REVIEW_TOKEN}"
    echo "  (set REDFLAG_REVIEW_TOKEN yourself for anything that isn't a demo)"
  else
    echo "  sign in with the REDFLAG_REVIEW_TOKEN you set"
  fi
  echo "======================================================================"
fi

exec "$@"
