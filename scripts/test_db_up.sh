#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"

docker compose -f docker-compose.test.yml up -d --wait

echo "Test Postgres ready at postgresql://test:test@localhost:5499/testdb"
