#!/bin/bash
cd /home/claude/work/sandbox/src
if [ "$1" = "bt" ]; then python3 final_bt.py $2 > /home/claude/work/sandbox/data/final_bt_s$2.log 2>&1; exit; fi
P='{"eta_cec":1.4,"om_cec":0.6,"eta_fr":1.4,"om_fr":0.6,"eta_cat":1.4,"om_cat":0.6,"win":30,"learn_inflow":0.25,"shrink":0.04,"learn_post":false,"eta_band":0,"kw":10,"pile_share":'$4',"noc_by_score":'$5'}'
python3 forecast.py "$P" $1 $3 > /home/claude/work/sandbox/data/fc6_s$1_p$4_n$5_$3.json 2> /home/claude/work/sandbox/data/fc6_s$1_p$4_n$5_$3.err
