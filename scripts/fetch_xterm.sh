#!/bin/sh
# Vendor pinned xterm.js assets locally. This is a development/build-time network step only.
set -eu
D="$(dirname "$0")/../src/rot/web"
B="https://cdn.jsdelivr.net/npm"
mkdir -p "$D"
curl -fL "$B/@xterm/xterm@5.5.0/lib/xterm.js" -o "$D/xterm.js"
curl -fL "$B/@xterm/xterm@5.5.0/css/xterm.css" -o "$D/xterm.css"
curl -fL "$B/@xterm/xterm@5.5.0/LICENSE" -o "$D/LICENSE-xterm.txt"
curl -fL "$B/@xterm/addon-fit@0.10.0/lib/addon-fit.js" -o "$D/addon-fit.js"
curl -fL "$B/@xterm/addon-fit@0.10.0/LICENSE" -o "$D/LICENSE-addon-fit.txt"
cat > "$D/ASSET-VERSIONS.txt" <<'EOF'
@xterm/xterm 5.5.0
@xterm/addon-fit 0.10.0
Source: https://www.npmjs.com/package/@xterm/xterm
Source: https://www.npmjs.com/package/@xterm/addon-fit
Assets are fetched at development/build time and loaded locally at runtime.
EOF
printf 'Vendored pinned xterm assets in %s\n' "$D"
