"""Set the site's domain and contact email everywhere (canonical links, sitemap, robots.txt, the site settings in app.js).
Usage: python3 tools/set_domain.py <domain> <contact email>      e.g. python3 tools/set_domain.py expressentrydrawsight.com contact@expressentrydrawsight.com
Run it from the repository's top folder, then commit and push."""
import sys, re, os, glob
dom, email = sys.argv[1].strip().lower().removeprefix('https://').removeprefix('http://').strip('/'), sys.argv[2].strip()
S = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site') if os.path.isdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site')) else sys.argv[3]
n = 0
for f in glob.glob(os.path.join(S, '*.html')) + [os.path.join(S, 'sitemap.xml'), os.path.join(S, 'robots.txt')]:
    t = open(f, encoding='utf-8').read()
    t2 = re.sub(r'https://[a-z0-9.-]+\.[a-z]{2,}(?=/)', 'https://' + dom, t) if 'canonical' in t or f.endswith(('.xml', '.txt')) else t
    t2 = re.sub(r'(<link rel="canonical" href=")https://[a-z0-9.-]+', r'\1https://' + dom, t2)
    t2 = re.sub(r'(<meta property="og:url" content=")https://[a-z0-9.-]+', r'\1https://' + dom, t2)
    if t2 != t: open(f, 'w', encoding='utf-8').write(t2); n += 1
a = os.path.join(S, 'assets', 'app.js'); t = open(a, encoding='utf-8').read()
t = re.sub(r"contact: '[^']*'", f"contact: '{email}'", t); t = re.sub(r"domain: '[^']*'", f"domain: '{dom}'", t)
open(a, 'w', encoding='utf-8').write(t)
print(f'domain set to {dom} in {n} files; contact email {email}')
