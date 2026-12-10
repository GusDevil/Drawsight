"""Set the site's domain and contact email everywhere (canonical links, sitemap, robots.txt, page text, the site settings in app.js).
Usage: python3 tools/set_domain.py <domain> <contact email>      e.g. python3 tools/set_domain.py expressentrydrawsight.com contact@expressentrydrawsight.com
Run it from the repository's top folder, then commit and push.
Only this site's own current address and contact email are replaced; links to other websites are never touched."""
import sys, re, os, glob
dom, email = sys.argv[1].strip().lower().removeprefix('https://').removeprefix('http://').strip('/'), sys.argv[2].strip()
here = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(here, '..', 'site') if os.path.isdir(os.path.join(here, '..', 'site')) else sys.argv[3]
a = os.path.join(S, 'assets', 'app.js'); js = open(a, encoding='utf-8').read()
old_dom = re.search(r"domain: '([^']*)'", js).group(1).strip().lower()
old_mail = re.search(r"contact: '([^']*)'", js).group(1).strip()
if not old_dom: sys.exit('app.js has no current domain to replace')
pat = re.compile(r'https?://(?:www\.)?' + re.escape(old_dom) + r'(?=[/"\'<\s]|$)')
n = 0
for f in glob.glob(os.path.join(S, '*.html')) + [os.path.join(S, 'sitemap.xml'), os.path.join(S, 'robots.txt')]:
    t = open(f, encoding='utf-8').read()
    t2 = pat.sub('https://' + dom, t)
    if old_mail: t2 = t2.replace(old_mail, email)
    if t2 != t: open(f, 'w', encoding='utf-8').write(t2); n += 1
js = js.replace(f"domain: '{old_dom}'", f"domain: '{dom}'").replace(f"contact: '{old_mail}'", f"contact: '{email}'")
open(a, 'w', encoding='utf-8').write(js)
print(f'domain {old_dom} -> {dom} and contact {old_mail} -> {email} in {n} files and app.js')
