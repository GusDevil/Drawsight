#!/bin/bash
cd /home/claude/work/sandbox/src
case "$1" in
  bt) python3 final_bt.py $2 > /home/claude/work/sandbox/data/final_bt_s$2.log 2>&1 ;;
  pre) python3 prereg_snapshot.py $2 > /home/claude/work/sandbox/data/prereg_snapshot_v3_s$2.json 2> /home/claude/work/sandbox/data/prereg_snapshot_v3_s$2.err ;;
  fc) P='{"eta_cec":1.4,"om_cec":0.6,"eta_fr":1.4,"om_fr":0.6,"eta_cat":1.4,"om_cat":0.6,"win":30,"learn_inflow":0.25,"shrink":0.04,"learn_post":false,"eta_band":0,"kw":10,"fr_ratio":8,"gamma_listed":0.3,"pile_share":'$4'}'
      python3 forecast.py "$P" $2 $3 > /home/claude/work/sandbox/data/fc9_s$2_p$4_$3.json 2> /home/claude/work/sandbox/data/fc9_s$2_p$4_$3.err ;;
esac
