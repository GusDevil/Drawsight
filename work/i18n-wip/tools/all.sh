#!/bin/bash
# all.sh <assets dir> <out dir> [bundle] : render every page variant
A=$1; O=$2; B=$3; mkdir -p $O
P='{"ds_score":"{\"total\":478}","ds_cats":"[\"CEC\",\"French\"]","ds_profile":"{\"pnp\":false}","ds_quick_score":"478"}'
run() { local name=$1; shift; env "$@" node /tmp/eq/page.js $A ${PG} $B > $O/$name.json 2> $O/$name.err || echo "FAIL $name: $(head -c 300 $O/$name.err)"; }
for PG in home forecasts lookback pool record how changelog readiness; do run $PG; run $PG-you LS="$P"; done
PG=forecasts; run forecasts-answer LS="$P" SEARCH="?answer=1&type=CEC"
PG=explore; run explore FILES=app.js,explore.js
for c in CEC French PNP Healthcare STEM Trades; do PG=category; run cat-$c FILES=app.js,category.js CATEGORY=$c; done
PG=static; run static
PG=home; run share FILES=app.js,pages.js,share.js
