// DrawSight's Worker: serves the static site from ./site, plus one tiny endpoint.
// /geo tells the page the visitor's country and province/state (from Cloudflare's own lookup of the connecting address),
// so ads can start non-personalised in Quebec (Law 25) and go through Google's consent screen in Europe.
// Nothing is stored or logged by this code; the answer is not cached.
export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (url.pathname === '/geo') {
      const cf = request.cf || {};
      return new Response(JSON.stringify({ country: cf.country || null, region: cf.regionCode || null }), {
        headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'private, no-store' },
      });
    }
    if (url.pathname === '/meta.json') {
      url.pathname = '/data/meta.json';
      return env.ASSETS.fetch(new Request(url, request));
    }
    return env.ASSETS.fetch(request);
  },
};
