#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd -- "${SCRIPT_DIR}/../.." && pwd)"
ARTIFACTS_DIR="${REPO_ROOT}/.lab-artifacts/trivy"

LOG_FILE="${1:-${ARTIFACTS_DIR}/trivy-debug.log}"
OUTPUT_FILE="${2:-${ARTIFACTS_DIR}/metadata.json}"

if [[ ! -f "$LOG_FILE" ]]; then
    echo "Erreur : fichier introuvable : $LOG_FILE" >&2
    exit 1
fi

DB_INFO=$(awk '
/DB info/ {
    for (i = 1; i <= NF; i++) {
        split($i, part, "=")
        if (part[1] == "schema") schema = part[2]
        if (part[1] == "updated_at") updated = part[2]
        if (part[1] == "next_update") next_update_value = part[2]
        if (part[1] == "downloaded_at") downloaded = part[2]
    }

    if (schema && updated && next_update_value && downloaded) {
        print schema "\t" updated "\t" next_update_value "\t" downloaded
        found = 1
        exit
    }
}
END {
    if (!found) exit 1
}' "$LOG_FILE") || {
    echo "Erreur : métadonnées de la base Trivy introuvables dans $LOG_FILE" >&2
    exit 1
}

IFS=$'\t' read -r SCHEMA UPDATED NEXT_UPDATE DOWNLOADED <<< "$DB_INFO"

mkdir -p "$(dirname "$OUTPUT_FILE")"

jq -n \
    --arg schema "$SCHEMA" \
    --arg updated "$UPDATED" \
    --arg next "$NEXT_UPDATE" \
    --arg downloaded "$DOWNLOADED" \
    '{
        vulnerabilityDatabase: {
            schemaVersion: ($schema | tonumber),
            updatedAt: $updated,
            nextUpdate: $next,
            downloadedAt: $downloaded
        }
    }' > "$OUTPUT_FILE"

echo "Métadonnées extraites avec succès : $OUTPUT_FILE"
