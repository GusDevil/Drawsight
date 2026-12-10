#!/usr/bin/env bash
# The models were built with fixed paths under /home/claude. On the GitHub runner we point those paths at this repository.
set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"
sudo mkdir -p /home/claude
sudo ln -sfn "$ROOT/work" /home/claude/work
for d in ee_model hist bt bt25 bt3 hw hc_noc recon nov22; do
  [ -e "$ROOT/work/$d" ] && sudo ln -sfn "$ROOT/work/$d" "/home/claude/$d"
done
ln -sfn "$ROOT/site" "$ROOT/work/site"
echo "paths ready"
