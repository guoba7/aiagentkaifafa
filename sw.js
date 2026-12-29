/* 站点级 Markdown 预览：拦截 .md 页面导航，返回排版后的 HTML（不改 .md 文件、不新增 HTML 页面） */
importScripts('./assets/marked.min.js', './assets/notebook-render.js');

self.addEventListener('install', function () {
  self.skipWaiting();
});

self.addEventListener('activate', function (event) {
  event.waitUntil(self.clients.claim());
});

/* 页面样式与 Notebook / 深色主题样式统一由 assets/notebook-render.js 提供 */

function esc(s) {
  return String(s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
    .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

self.addEventListener('fetch', function (event) {
  var req = event.request;
  if (req.method !== 'GET' || req.mode !== 'navigate') return;
  var url = new URL(req.url);
  var lower = url.pathname.toLowerCase();
  var isMd = lower.endsWith('.md');
  var isNb = lower.endsWith('.ipynb');
  var isSrt = lower.endsWith('.srt');
  var isCode = /\.(sh|bash|py|json|js|txt|yml|yaml|toml)$/.test(lower);
  if (!isMd && !isNb && !isSrt && !isCode) return;

  event.respondWith((async function () {
    var res = await fetch(url.href, { credentials: 'same-origin' });
    if (!res.ok) return res;
    var raw = await res.text();
    if (url.searchParams.has('raw')) {
      return new Response(raw, { headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    }
    var baseDir = url.href.slice(0, url.href.lastIndexOf('/') + 1);
    var body = isNb ? self.renderNotebook(raw, baseDir)
      : isSrt ? self.renderSubtitle(raw, baseDir)
      : isCode ? '<pre class="code-view">' + esc(raw) + '</pre>'
      : self.marked.parse(raw);
    // 让 Markdown 整页预览里的链接：加 data-fullpage（不被弹窗拦截）+ 新标签打开（整页渲染）
    body = body.replace(/<a\s/gi, '<a data-fullpage target="_blank" rel="noopener" ');
    body = body.replace(/(<a\s[^>]*?href=|<img\s[^>]*?src=)"([^"]*)"/gi, function (m, prefix, val) {
      if (/^(https?:|mailto:|#|data:)/i.test(val)) return m;
      return prefix + '"' + new URL(val, baseDir).href + '"';
    });
    var name = decodeURIComponent(url.pathname.split('/').pop());
    var scope = self.registration.scope;
    var rawUrl = url.href + (url.search ? '&' : '?') + 'raw=1';
    var html = '<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">'
      + '<meta name="viewport" content="width=device-width,initial-scale=1">'
      + '<title>' + esc(name) + '</title><style>' + (self.PREVIEW_PAGE_CSS || '')
      + ((isNb || isSrt) ? (self.NOTEBOOK_CSS || '') : '')
      + 'article pre.code-view{background:#f4f6fa;padding:16px;border-radius:8px;overflow:auto;font-family:Consolas,Menlo,Monaco,monospace;font-size:13px;line-height:1.65;white-space:pre}'
      + '</style></head><body>'
      + '<div class="bar"><a href="' + esc(scope) + '">返回首页</a>'
      + '<span class="name">' + esc(name) + '</span>'
      + '<a class="raw" href="' + esc(rawUrl) + '">查看源码</a></div>'
      + '<article>' + body + '</article>'
      + '<script src="' + esc(scope + 'assets/notebook-render.js') + '"></script>'
      + '<script>if (window.initNotebookTheme) window.initNotebookTheme();</script>'
      + '</body></html>';
    return new Response(html, { headers: { 'Content-Type': 'text/html; charset=utf-8' } });
  })());
});
