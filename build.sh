#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
export PLAYWRIGHT_BROWSERS_PATH="${PLAYWRIGHT_BROWSERS_PATH:-$(pwd)/.playwright}"
playwright install chromium
