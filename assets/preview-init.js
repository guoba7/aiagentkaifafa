/* 公共预览入口：Markdown / Jupyter Notebook 弹窗预览 + Service Worker 注册
 * 所有 HTML 只需引入本文件一次；依赖与样式均从本文件所在的 assets 目录按需加载。
 */
(function () {
  var script = document.currentScript;
  var assetsBase = script && script.src
    ? new URL('.', script.src)
    : new URL('./assets/', location.href);
  var rootBase = new URL('../', assetsBase);

  // 整页预览：拦截直接打开 .md / .ipynb 的导航请求
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    navigator.serviceWorker.register(new URL('sw.js', rootBase).href, {
      scope: rootBase.href
    }).catch(function () {});
  }

  function load(name, done) {
    var el = document.createElement('script');
    el.src = new URL(name, assetsBase).href;
    el.onload = done;
    document.head.appendChild(el);
  }

  function initPreview() {
    var css = (window.NOTEBOOK_CSS || '') + (window.PREVIEW_DIALOG_CSS || '')
      + '.md-dialog__body pre.code-view{background:var(--code,#f4f6fa);color:var(--color-text,#1a2233);padding:16px;border-radius:8px;overflow:auto;'
      + 'font-family:Consolas,Menlo,Monaco,monospace;font-size:13px;line-height:1.65;white-space:pre}'
      + '.md-dialog.nb-dark .md-dialog__body pre.code-view{background:var(--code,#2d2d2d);color:var(--color-text,#d4d4d4)}';
    if (css && !document.getElementById('nb-preview-style')) {
      var st = document.createElement('style');
      st.id = 'nb-preview-style';
      st.textContent = css;
      document.head.appendChild(st);
    }

    var dialog = document.createElement('dialog');
    dialog.className = 'md-dialog';
    dialog.innerHTML = '<div class="md-dialog__bar"><span class="md-dialog__title"></span>'
      + '<span class="md-dialog__actions">'
      + '<button class="md-dialog__open" type="button" title="在新标签页打开当前文件">在新标签打开</button>'
      + '<button class="md-dialog__close" type="button">关闭</button>'
      + '</span></div>'
      + '<div class="md-dialog__body"></div>';
    document.body.appendChild(dialog);
    try { if (window.initNotebookTheme) window.initNotebookTheme(dialog); } catch (e) {}
    var currentUrl = null;
    dialog.querySelector('.md-dialog__close').addEventListener('click', function () { dialog.close(); });
    dialog.querySelector('.md-dialog__open').addEventListener('click', function () {
      if (currentUrl) window.open(currentUrl, '_blank', 'noopener');
    });
    dialog.addEventListener('click', function (e) { if (e.target === dialog) dialog.close(); });

    document.addEventListener('click', async function (e) {
      var a = e.target.closest && e.target.closest('a[href]');
      if (!a || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
      // 整页预览：带 data-fullpage 的链接不弹窗拦截，交给浏览器导航（新标签 → SW 整页渲染）
      if (a.hasAttribute('data-fullpage')) return;
      var url = new URL(a.href, location.href);
      var lower = url.pathname.toLowerCase();
      var isMd = lower.endsWith('.md');
      var isNb = lower.endsWith('.ipynb');
      var isSrt = lower.endsWith('.srt');
      var isCode = /\.(sh|bash|py|json|js|txt|yml|yaml|toml)$/.test(lower);
      if (!isMd && !isNb && !isSrt && !isCode) return;
      e.preventDefault();
      try {
        if ((isMd || isNb) && !window.marked) throw new Error('marked 未加载');
        var res = await fetch(url.href);
        if (!res.ok) throw new Error('HTTP ' + res.status);
        var raw = await res.text();
        var baseDir = url.href.slice(0, url.href.lastIndexOf('/') + 1);
        var body = dialog.querySelector('.md-dialog__body');
        if (isNb) {
          if (!window.renderNotebook) throw new Error('Notebook 渲染器未加载');
          body.innerHTML = window.renderNotebook(raw, baseDir);
        } else if (isSrt) {
          if (!window.renderSubtitle) throw new Error('字幕渲染器未加载');
          body.innerHTML = window.renderSubtitle(raw, baseDir);
        } else if (isCode) {
          var escaped = raw.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
          body.innerHTML = '<pre class="code-view"><code>' + escaped + '</code></pre>';
        } else {
          body.innerHTML = window.marked.parse(raw);
        }
        body.querySelectorAll('a[href], img[src]').forEach(function (el) {
          var attr = el.tagName === 'A' ? 'href' : 'src';
          var v = el.getAttribute(attr);
          if (v && !/^(https?:|mailto:|#|data:)/i.test(v)) {
            el.setAttribute(attr, new URL(v, baseDir).href);
          }
        });
        body.querySelectorAll('a[href]').forEach(function (el) {
          el.target = '_blank';
          el.rel = 'noopener';
        });
        dialog.querySelector('.md-dialog__title').textContent = decodeURIComponent(url.pathname.split('/').pop());
        currentUrl = url.href;
        try { if (window.syncPreviewTheme) window.syncPreviewTheme(dialog); } catch (e) {}
        dialog.showModal();
      } catch (err) {
        location.href = url.href;
      }
    });
  }

  load('marked.min.js', function () {
    // 带版本号加载，避免浏览器 HTTP 缓存命中旧版主题联动逻辑
    load('notebook-render.js?v=20261230', initPreview);
  });
})();
