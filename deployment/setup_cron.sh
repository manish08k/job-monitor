#!/usr/bin/env bash
# deployment/setup_cron.sh – Install job-monitor cron entry.
# Run once: bash deployment/setup_cron.sh

set -euo pipefail

APP_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="$APP_DIR/.venv/bin/python"
LOG="$APP_DIR/logs/cron.log"
CRON_CMD="cd $APP_DIR && $PYTHON cli.py scan >> $LOG 2>&1"

# Add cron entry if not already present (every 3 hours)
CRON_LINE="0 */3 * * * $CRON_CMD"
( crontab -l 2>/dev/null | grep -qF "$APP_DIR/cli.py scan" ) \
  && echo "Cron entry already exists." \
  || ( crontab -l 2>/dev/null; echo "$CRON_LINE" ) | crontab -

echo "✅ Cron installed: runs every 3 hours"
echo "   Log: $LOG"
echo ""
echo "Verify with: crontab -l"
