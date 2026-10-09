#!/bin/sh
# Everything a CI run would check, in one command. Stops at the first failure.
set -eu
cd "$(dirname "$0")/.."
.venv/bin/python -m pytest -q
.venv/bin/mypy src tests
cd web
pnpm vitest run
pnpm next typegen
pnpm tsc --noEmit
pnpm eslint
