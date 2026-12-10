#!/bin/bash
# args: seed learn_post cec
cd /home/claude/work/sandbox/src
P='{"eta_cec":1.4,"om_cec":0.6,"eta_fr":1.4,"om_fr":0.6,"eta_cat":1.4,"om_cat":0.6,"win":30,"learn_inflow":0.25,"shrink":0.04,"learn_post":'$2'}'
python3 forecast.py "$P" $1 $3 > /home/claude/work/sandbox/data/fc2_s$1_l$2_$3.json 2> /home/claude/work/sandbox/data/fc2_s$1_l$2_$3.err
