#!/usr/bin/env bash
# Rewrites the Next static export (./out) into ./publish for hosts that reserve the "_" prefix.
set -e
rm -rf publish && cp -r out publish
mv publish/_next publish/next
if [ -d "publish/next/static/chunks/app/issuers/[ticker]" ]; then
  mv "publish/next/static/chunks/app/issuers/[ticker]" publish/next/static/chunks/app/issuers/ticker
fi
grep -rl --include='*.html' --include='*.js' --include='*.txt' --include='*.css' -e '_next' -e 'ticker%5D' -e '\[ticker\]' publish \
  | xargs sed -i -e 's#/_next/#/next/#g' -e 's#"_next#"next#g' -e 's#%5Bticker%5D#ticker#g' -e 's#\[ticker\]#ticker#g'
find publish -type f | sort
# Hosts also reserve "_"-prefixed path segments: rename the remaining ones and drop pages-router leftovers.
BM=$(ls -d publish/next/static/*/ | head -1)
mv "$BM/_buildManifest.js" "$BM/buildManifest.js"; mv "$BM/_ssgManifest.js" "$BM/ssgManifest.js"
mv publish/next/static/chunks/app/_not-found publish/next/static/chunks/app/not-found
rm -rf publish/next/static/chunks/pages publish/404.html
grep -rl --include='*.html' --include='*.js' --include='*.txt' -e '_buildManifest' -e '_ssgManifest' -e '_not-found' publish \
  | xargs sed -i -e 's#_buildManifest#buildManifest#g' -e 's#_ssgManifest#ssgManifest#g' -e 's#app/_not-found#app/not-found#g'
find publish -path '*/_*' -o -name '_*' | grep . && echo "WARNING: underscore paths remain" || echo "ok: no underscore paths"
