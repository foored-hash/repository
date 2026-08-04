#!/bin/sh
set -e

TEMPLATE=/etc/alertmanager/alertmanager.yml.template
CONFIG=/etc/alertmanager/alertmanager.yml

EXTERNAL_URL="${ALERTMANAGER_EXTERNAL_URL:-http://localhost:9093/}"

if [ -f "$TEMPLATE" ]; then
    echo "Generating $CONFIG from $TEMPLATE ..."
    sed "s|\${FEISHU_ADAPTER_URL}|${FEISHU_ADAPTER_URL}|g" "$TEMPLATE" > "$CONFIG"
    echo "Done."
else
    echo "Warning: $TEMPLATE not found, using existing $CONFIG (if any)."
fi

exec /bin/alertmanager --config.file="$CONFIG" \
    --storage.path=/alertmanager \
    --web.external-url="$EXTERNAL_URL" \
    "$@"