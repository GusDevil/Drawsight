import sys, json
sys.path.insert(0, '/home/claude/drawsight/tools')
import build_languages as B
keys = B.all_keys() | B.data_strings()
S = {k: '⟦' + k + '⟧' for k in keys}
lang = {'code': 'fr', 'locale': 'zh-Hans', 'dir': 'ltr', 'name': 'Pseudo', 'status': 'review'}
open('/tmp/pseudo/bundle.js', 'w').write(B.bundle(lang, S, B.PAGES))
