/* 公共预览入口：.md / .ipynb / .srt 与代码文件统一在新标签页整页打开（由 sw.js 渲染，不再弹窗） */
(function () {
  var script = document.currentScript;
  var assetsBase = script && script.src
    ? new URL('.', script.src)
    : new URL('./assets/', location.href);
  var rootBase = new URL('../', assetsBase);

  // 整页预览：注册站点级 Service Worker，拦截 .md / .ipynb 等导航请求
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register(new URL('sw.js', rootBase).href, {
      scope: rootBase.href
    }).catch(function () {});
  }

  function isPreviewFile(url) {
    var lower = url.pathname.toLowerCase();
    return lower.endsWith('.md') || lower.endsWith('.ipynb') || lower.endsWith('.srt')
      || /\.(sh|bash|py|json|js|txt|yml|yaml|toml)$/.test(lower);
  }

  // 页面加载时先把所有资源链接改为「新标签页导航」：
  // 教材里的 .ipynb/.md 链接常带 download 属性，会强制下载而不触发 SW 整页预览
  function markLinks() {
    var links = document.querySelectorAll('a[href]');
    for (var i = 0; i < links.length; i++) {
      var a = links[i];
      var url;
      try { url = new URL(a.href, location.href); } catch (err) { continue; }
      if (!isPreviewFile(url)) continue;
      a.removeAttribute('download');
      a.target = '_blank';
      a.rel = 'noopener';
    }
  }
  markLinks();
  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', markLinks);
  } else {
    setTimeout(markLinks, 0);
  }
  document.addEventListener('click', function (e) {
    if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button) return;
    var a = e.target.closest && e.target.closest('a[href]');
    if (!a) return;
    var url;
    try { url = new URL(a.href, location.href); } catch (err) { return; }
    if (!isPreviewFile(url)) return;
    a.removeAttribute('download');
    a.target = '_blank';
    a.rel = 'noopener';
  });
})();
