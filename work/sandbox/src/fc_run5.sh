#!/bin/bash
cd /home/claude/work/sandbox/src
P='{"eta_cec":1.4,"om_cec":0.6,"eta_fr":1.4,"om_fr":0.6,"eta_cat":1.4,"om_cat":0.6,"win":30,"learn_inflow":0.25,"shrink":0.04,"learn_post":false,"eta_band":0,"kw":'$2',"pile_share":'$4'}'
python3 forecast.py "$P" $1 $3 > /home/claude/work/sandbox/data/fc5_s$1_k$2_p$4_$3.json 2> /home/claude/work/sandbox/data/fc5_s$1_k$2_p$4_$3.err
