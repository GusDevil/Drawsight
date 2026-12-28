"""Set the site's follow links (footer on every page, home, forecasts and the alerts page) in one place: SITE.social in app.js.
Usage: python3 tools/set_social.py [--telegram URL] [--facebook URL] [--instagram URL]
  e.g. python3 tools/set_social.py --telegram https://t.me/drawsight --instagram https://www.instagram.com/drawsight/
Run it from the repository's top folder, then commit and push. A platform left out keeps its current address; pass "" to remove one.
An empty address shows no link at all. Only https addresses on the platform's own domain are accepted."""
import argparse, os, re, sys
from urllib.parse import urlsplit

HOSTS = {'telegram': {'t.me', 'telegram.me'},
         'facebook': {'facebook.com', 'www.facebook.com', 'm.facebook.com'},
         'instagram': {'instagram.com', 'www.instagram.com'}}
APP = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site', 'assets', 'app.js')
LINE = re.compile(r"social: \{telegram: '([^']*)', facebook: '([^']*)', instagram: '([^']*)'\}")


def check(platform, url):
    url = url.strip()
    if not url:
        return ''
    parts = urlsplit(url)
    if parts.scheme != 'https' or parts.hostname not in HOSTS[platform] or parts.username or parts.port \
            or not re.fullmatch(r'/[A-Za-z0-9._/+-]+', parts.path or '') or parts.query or parts.fragment or "'" in url:
        sys.exit(f'{platform}: give the page address, like https://{sorted(HOSTS[platform])[0]}/yourname (got {url!r})')
    return url


def main(argv=None, app=APP):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    for platform in HOSTS:
        parser.add_argument('--' + platform)
    args = parser.parse_args(argv)
    js = open(app, encoding='utf-8').read()
    m = LINE.search(js)
    if not m:
        sys.exit('app.js has no social line to update')
    now = dict(zip(HOSTS, m.groups()))
    for platform in HOSTS:
        if getattr(args, platform) is not None:
            now[platform] = check(platform, getattr(args, platform))
    js = js[:m.start()] + "social: {telegram: '%(telegram)s', facebook: '%(facebook)s', instagram: '%(instagram)s'}" % now + js[m.end():]
    open(app, 'w', encoding='utf-8').write(js)
    for platform, url in now.items():
        print(f'{platform}: {url or "(no link)"}')


if __name__ == '__main__':
    main()
