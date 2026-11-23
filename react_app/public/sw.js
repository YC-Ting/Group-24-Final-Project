const offlinePage = `<!doctype html>
<html lang="zh-Hant">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#eef0d3">
<title>NTHU Friends</title>
<style>
  body { margin: 0; padding: 2rem 1rem; background: #eef0d3; color: #203a29; font: 1rem system-ui, sans-serif; }
  main { max-width: 28rem; margin: 8vh auto; padding: 1.5rem; background: #fffef8; border-radius: 1.25rem; }
  a { display: inline-block; padding: .75rem 1rem; color: white; background: #386744; border-radius: .75rem; }
</style>
<main>
  <h1>NTHU Friends</h1>
  <p>目前無法連線，請確認網路後再試。</p>
  <p lang="en">Check your internet connection and try again.</p>
  <a href="/">重試 <span lang="en">Try again</span></a>
</main>
</html>`;

self.addEventListener('activate', event => {
  event.waitUntil(self.clients.claim());
});

self.addEventListener('fetch', event => {
  const {request} = event;
  const url = new URL(request.url);
  if (request.mode !== 'navigate' || request.method !== 'GET'
      || url.origin !== self.location.origin || url.pathname !== '/') return;

  event.respondWith(fetch(request).catch(() => new Response(offlinePage, {
    status: 503,
    headers: {'Content-Type': 'text/html; charset=utf-8', 'Cache-Control': 'no-store'},
  })));
});
