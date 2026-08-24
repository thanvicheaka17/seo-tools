#!/bin/sh
set -e

# Ensure Google's amphtml-validator CLI is available (skipped when already baked into the image).
if [ ! -x ".amp-validator/node_modules/.bin/amphtml-validator" ]; then
  echo "Installing amphtml-validator..."
  npm install --prefix .amp-validator
fi

exec "$@"
