/* Jupyter Notebook 静态预览渲染器（VS Code Notebook 风格）：语法高亮 + 单元格 / 输出排版 */
(function (root) {
  function esc(s) {
    return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;')
      .replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }
  function srcText(s) {
    return Array.isArray(s) ? s.join('') : String(s == null ? '' : s);
  }
  function md(src) {
    var html = root.marked && typeof root.marked.parse === 'function'
      ? root.marked.parse(src)
      : '<pre>' + esc(src) + '</pre>';
    return highlightMarkdownCode(html);
  }

  var PY_KW = /^(?:False|None|True|and|as|assert|async|await|break|class|continue|def|del|elif|else|except|finally|for|from|global|if|import|in|is|lambda|nonlocal|not|or|pass|raise|return|try|while|with|yield|match|case)$/;
  var PY_BI = /^(?:abs|all|any|bool|dict|enumerate|filter|float|format|frozenset|getattr|hasattr|hash|id|int|isinstance|issubclass|iter|len|list|map|max|min|next|object|open|print|range|repr|reversed|round|set|setattr|slice|sorted|str|sum|super|tuple|type|vars|zip|Exception|ValueError|TypeError|KeyError|RuntimeError|OSError|AssertionError|NotImplementedError|self|cls)$/;

  function highlightPython(code) {
    var re = /(#[^\n]*)|("""[\s\S]*?"""|'''[\s\S]*?'''|"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')|(@[A-Za-z_]\w*)|(\b\d+(?:\.\d+)?(?:[eE][+-]?\d+)?\b)|(\b[A-Za-z_]\w*\b)/g;
    var out = '', last = 0, m;
    while ((m = re.exec(code)) !== null) {
      out += esc(code.slice(last, m.index));
      var t = m[0], cls = '';
      if (m[1]) cls = 'tok-com';
      else if (m[2]) cls = 'tok-str';
      else if (m[3]) cls = 'tok-dec';
      else if (m[4]) cls = 'tok-num';
      else if (m[5]) {
        if (PY_KW.test(t)) cls = 'tok-kw';
        else if (PY_BI.test(t)) cls = 'tok-bi';
        else if (/^\s*\(/.test(code.slice(re.lastIndex))) cls = 'tok-fn';
      }
      out += cls ? '<span class="' + cls + '">' + esc(t) + '</span>' : esc(t);
      last = re.lastIndex;
    }
    return out + esc(code.slice(last));
  }

  function highlightMarkdownCode(html) {
    return html.replace(/(<pre><code([^>]*)>)([\s\S]*?)(<\/code><\/pre>)/gi, function (m, open, attrs, body, close) {
      var lang = (attrs.match(/language-([\w+-]+)/i) || [])[1] || '';
      if (lang && !/^(py|python|python3)$/i.test(lang)) return m;
      var raw = body.replace(/&lt;/g, '<').replace(/&gt;/g, '>')
        .replace(/&quot;/g, '"').replace(/&amp;/g, '&');
      return open + highlightPython(raw) + close;
    });
  }

  function renderOutput(o) {
    if (!o || typeof o !== 'object') return '';
    var type = o.output_type;
    var data = o.data || {};
    var parts = [];

    if (type === 'error') {
      var errText = (o.ename ? esc(o.ename) + ': ' + esc(o.evalue || '') + '\n' : '')
        + esc((o.traceback || []).join('\n'));
      return '<div class="nb-output nb-error"><div class="nb-output-body"><pre>' + errText + '</pre></div></div>';
    }
    if (type === 'stream') {
      var cls = o.name === 'stderr' ? ' nb-stderr' : '';
      return '<div class="nb-output' + cls + '"><div class="nb-output-body"><pre>' + esc(srcText(o.text)) + '</pre></div></div>';
    }

    if (data['text/html']) {
      parts.push('<div class="nb-output-html">' + String(srcText(data['text/html'])) + '</div>');
    } else if (data['image/png']) {
      parts.push('<div class="nb-output-img"><img src="data:image/png;base64,'
        + String(data['image/png']).replace(/\s+/g, '') + '" alt="output"></div>');
    } else if (data['image/jpeg']) {
      parts.push('<div class="nb-output-img"><img src="data:image/jpeg;base64,'
        + String(data['image/jpeg']).replace(/\s+/g, '') + '" alt="output"></div>');
    } else if (data['image/svg+xml']) {
      parts.push('<div class="nb-output-html">' + String(srcText(data['image/svg+xml'])) + '</div>');
    } else if (data['text/markdown']) {
      parts.push('<div class="nb-md">' + md(srcText(data['text/markdown'])) + '</div>');
    } else if (data['text/plain']) {
      parts.push('<pre>' + esc(srcText(data['text/plain'])) + '</pre>');
    }
    return '<div class="nb-output"><div class="nb-output-body">' + parts.join('') + '</div></div>';
  }

  function renderNotebook(raw) {
    var nb;
    try {
      nb = typeof raw === 'string' ? JSON.parse(raw) : raw;
    } catch (e) {
      return '<pre>' + esc(raw) + '</pre>';
    }
    var cells = Array.isArray(nb && nb.cells) ? nb.cells : [];
    var meta = (nb && nb.metadata) || {};
    var kernel = (meta.kernelspec && meta.kernelspec.display_name)
      || (meta.language_info && meta.language_info.name) || 'Python 3';
    // 渲染时就按宿主主题给根容器定色，避免动态插入弹窗时短暂或持续出现白底
    var dark = typeof document !== 'undefined' && hostThemeDark();
    var out = '<div class="nb-root' + (dark ? ' nb-dark' : '') + '">'
      + '<div class="nb-header"><div class="nb-header-info">'
      + '<span class="nb-icon">◈</span> Jupyter Notebook · ' + cells.length + ' 个单元格 · 内核：' + esc(kernel)
      + ' <span class="nb-hint">（静态预览，不执行代码）</span></div>'
      + '<button class="nb-theme-btn" type="button">' + (dark ? '浅色主题' : 'VS Code 深色') + '</button></div>';

    cells.forEach(function (c, i) {
      var src = srcText(c && c.source);
      if (c && c.cell_type === 'markdown') {
        out += '<div class="nb-cell nb-md" data-cell="' + i + '">' + md(src) + '</div>';
      } else if (c && c.cell_type === 'code') {
        out += '<div class="nb-cell nb-code" data-cell="' + i + '">'
          + '<div class="nb-editor"><pre><code class="language-python">' + highlightPython(src) + '</code></pre></div>';
        var outputs = Array.isArray(c.outputs) ? c.outputs : [];
        if (outputs.length) {
          out += '<div class="nb-outputs">' + outputs.map(renderOutput).join('') + '</div>';
        }
        out += '</div>';
      } else {
        out += '<div class="nb-cell nb-raw" data-cell="' + i + '"><pre>' + esc(src) + '</pre></div>';
      }
    });
    return out + '</div>';
  }

  function renderSubtitle(raw) {
    var text = String(raw == null ? '' : raw).replace(/^\uFEFF/, '').replace(/\r\n?/g, '\n').trim();
    var blocks = text ? text.split(/\n{2,}/) : [];
    var items = [];
    blocks.forEach(function (block) {
      var lines = block.split('\n').map(function (l) { return l.trim(); }).filter(Boolean);
      if (!lines.length) return;
      var timeIdx = -1;
      for (var i = 0; i < lines.length; i++) {
        if (lines[i].indexOf('-->') !== -1) { timeIdx = i; break; }
      }
      var idx = '', time = '', contentLines = [];
      if (timeIdx === -1) {
        contentLines = lines;
      } else {
        time = lines[timeIdx].replace(/\s+/g, ' ');
        if (timeIdx > 0 && /^\d+$/.test(lines[0])) idx = lines[0];
        contentLines = lines.slice(timeIdx + 1);
      }
      items.push({ idx: idx, time: time, text: contentLines.join('\n') });
    });
    var dark = typeof document !== 'undefined' && hostThemeDark();
    var out = '<div class="nb-root srt-root' + (dark ? ' nb-dark' : '') + '">'
      + '<div class="nb-header"><div class="nb-header-info">'
      + '<span class="nb-icon">◈</span> 字幕预览 · ' + items.length + ' 条'
      + ' <span class="nb-hint">（SRT 静态预览，不播放音视频）</span></div>'
      + '<button class="nb-theme-btn" type="button">' + (dark ? '浅色主题' : 'VS Code 深色') + '</button></div>'
      + '<div class="srt-toolbar"><input class="srt-search" type="search" placeholder="搜索字幕内容或时间轴…">'
      + '<span class="srt-count"></span></div>'
      + '<ol class="srt-list">';
    items.forEach(function (it, i) {
      out += '<li class="srt-item"' + (it.idx ? ' data-index="' + esc(it.idx) + '"' : '') + '>'
        + '<div class="srt-meta">'
        + '<span class="srt-idx">#' + esc(it.idx || String(i + 1)) + '</span>'
        + (it.time ? '<time class="srt-time">' + esc(it.time) + '</time>' : '')
        + '</div><div class="srt-text">' + esc(it.text) + '</div></li>';
    });
    return out + '</ol></div>';
  }

  var CSS = [
    '.nb-root{--nb-bg:#fff;--nb-surface:#f8f9fb;--nb-editor:#f6f8fa;--nb-border:#e1e4e8;--nb-text:#24292f;--nb-muted:#6e7781;--nb-accent:#57606a;--nb-kw:#cf222e;--nb-str:#0a3069;--nb-num:#0550ae;--nb-com:#6e7781;--nb-fn:#8250df;--nb-bi:#953800;--nb-dec:#8250df;--nb-bar:#f3f5f8;--nb-out:#f6f8fa;--nb-inline:#f4f6fa;--nb-quote:#f8faff;--nb-link:#0969da;--nb-err-bg:#fff1f0;--nb-err-border:#ffccc7;--nb-err-text:#a8071a;--nb-stderr:#b75000;',
    'font-family:-apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif;color:var(--nb-text);background:var(--nb-bg)}',
    '.nb-root.nb-dark{--nb-bg:#1e1e1e;--nb-surface:#252526;--nb-editor:#1e1e1e;--nb-border:#3c3c3c;--nb-text:#d4d4d4;--nb-muted:#9d9d9d;--nb-accent:#9cdcfe;--nb-kw:#c586c0;--nb-str:#ce9178;--nb-num:#b5cea8;--nb-com:#6a9955;--nb-fn:#dcdcaa;--nb-bi:#4ec9b0;--nb-dec:#c586c0;--nb-bar:#2d2d2d;--nb-out:#1e1e1e;--nb-inline:#2d2d2d;--nb-quote:#252526;--nb-link:#4fc1ff;--nb-err-bg:#2d1616;--nb-err-border:#5c2b2b;--nb-err-text:#ffb4ab;--nb-stderr:#ce9178}',
    '.nb-header{display:flex;align-items:center;justify-content:space-between;gap:12px;padding:10px 14px;margin:0 0 18px;background:var(--nb-bar);border:1px solid var(--nb-border);border-radius:8px;font-size:13px;font-weight:600}',
    '.nb-icon{color:var(--nb-bi);margin-right:4px}',
    '.nb-hint{font-weight:400;color:var(--nb-muted);margin-left:8px}',
    '.nb-theme-btn{border:1px solid var(--nb-border);background:var(--nb-bg);color:var(--nb-accent);border-radius:6px;padding:4px 10px;font-size:12px;cursor:pointer;white-space:nowrap}',
    '.nb-cell{margin:0 0 16px}',
    '.nb-md{line-height:1.75}',
    '.nb-md a{color:var(--nb-link)}',
    '.nb-md h1{font-size:24px;border-bottom:1px solid var(--nb-border);padding-bottom:6px;margin:0 0 12px}',
    '.nb-md h2{font-size:19px;margin:18px 0 8px}',
    '.nb-md h3{font-size:16px;margin:14px 0 6px}',
    '.nb-md blockquote{margin:1em 0;padding:6px 16px;border-left:3px solid var(--nb-link);color:var(--nb-muted);background:var(--nb-quote);border-radius:0 6px 6px 0}',
    '.nb-md hr{border:0;border-top:1px solid var(--nb-border);margin:1.4em 0}',
    '.nb-md table{border-collapse:collapse;display:block;overflow:auto;max-width:100%}',
    '.nb-md th,.nb-md td{border:1px solid var(--nb-border);padding:6px 10px}',
    '.nb-md th{background:var(--nb-bar)}',
    '.nb-md pre,.nb-output pre,.nb-raw pre{margin:8px 0;background:var(--nb-editor);border:1px solid var(--nb-border);border-radius:6px;padding:10px 14px;overflow-x:auto;white-space:pre;word-break:normal;font:13px/1.6 "SF Mono",Menlo,Consolas,"Cascadia Code",monospace}',
    '.nb-md code{background:var(--nb-inline);padding:2px 5px;border-radius:4px;font:13px "SF Mono",Menlo,Consolas,monospace}',
    '.nb-md pre code{background:none;padding:0;font:inherit}',
    '.nb-editor{width:100%;box-sizing:border-box;background:var(--nb-editor);border:1px solid var(--nb-border);border-radius:6px;padding:10px 14px;overflow-x:auto}',
    '.nb-editor pre{margin:0;white-space:pre;word-break:normal;font:13.5px/1.65 "SF Mono",Menlo,Consolas,"Cascadia Code",monospace;tab-size:4}',
    '.nb-editor code{font:inherit;background:none;padding:0}',
    '.nb-outputs{margin-top:8px;border-top:1px dashed var(--nb-border);padding-top:8px}',
    '.nb-output{margin:6px 0}',
    '.nb-output-body{min-width:0}',
    '.nb-output-body pre{margin:0;white-space:pre;overflow-x:auto;font:13px/1.6 "SF Mono",Menlo,Consolas,monospace}',
    '.nb-output-html,.nb-output-img{max-width:100%;overflow-x:auto}',
    '.nb-output-img img{max-width:100%}',
    '.nb-error{background:var(--nb-err-bg);border:1px solid var(--nb-err-border);border-radius:6px;padding:8px 12px;color:var(--nb-err-text)}',
    '.nb-stderr pre{color:var(--nb-stderr)}',
    '.nb-raw pre{background:var(--nb-editor);border:1px solid var(--nb-border)}',
    '.tok-kw{color:var(--nb-kw);font-weight:600}',
    '.tok-str{color:var(--nb-str)}',
    '.tok-num{color:var(--nb-num)}',
    '.tok-com{color:var(--nb-com);font-style:italic}',
    '.tok-fn{color:var(--nb-fn)}',
    '.tok-bi{color:var(--nb-bi)}',
    '.tok-dec{color:var(--nb-dec)}',
    '.md-dialog.nb-dark{background:var(--color-bg,#1e1e1e);color:var(--color-text,#d4d4d4)}',
    '.md-dialog.nb-dark::backdrop{background:var(--shadow,rgba(0,0,0,.68))}',
    '.md-dialog.nb-dark .md-dialog__bar{background:var(--color-surface,#252526);border-bottom-color:var(--color-border,#3c3c3c)}',
    '.md-dialog.nb-dark .md-dialog__title{color:var(--color-text,#d4d4d4)}',
    '.md-dialog.nb-dark .md-dialog__open{background:var(--color-surface,#2d2d2d);color:var(--color-accent,#9cdcfe)}',
    '.md-dialog.nb-dark .md-dialog__close{background:var(--color-surface,#2d2d2d);color:var(--color-text-muted,#9d9d9d)}',
    '.md-dialog.nb-dark .md-dialog__body{background:var(--color-bg,#1e1e1e);color:var(--color-text,#d4d4d4)}',
    '.md-dialog.nb-dark .md-dialog__body a{color:var(--color-accent,#4fc1ff)}',
    '.md-dialog.nb-dark .md-dialog__body pre,.md-dialog.nb-dark .md-dialog__body code{background:var(--code,#2d2d2d);color:var(--color-text,#d4d4d4)}',
    '.md-dialog.nb-dark .md-dialog__body pre code,.md-dialog.nb-dark .md-dialog__body .nb-editor code{background:none;padding:0}',
    '.md-dialog.nb-dark .md-dialog__body table,.md-dialog.nb-dark .md-dialog__body th,.md-dialog.nb-dark .md-dialog__body td{border-color:var(--color-border,#3c3c3c)}',
    '.md-dialog.nb-dark .md-dialog__body th{background:var(--color-surface,#2d2d2d)}',
    '.md-dialog.nb-dark .md-dialog__body blockquote{background:var(--color-surface,#252526);border-left-color:var(--color-accent,#4fc1ff);color:var(--color-text-muted,#9d9d9d)}',
    '.md-dialog.nb-dark .md-dialog__body hr{border-top-color:var(--color-border,#3c3c3c)}',
    'body.nb-dark{background:#1e1e1e;color:#d4d4d4}',
    'body.nb-dark .bar{background:#252526;border-bottom-color:#3c3c3c}',
    'body.nb-dark .bar a{color:#4fc1ff}',
    'body.nb-dark .bar .name{color:#9d9d9d}',
    'body.nb-dark article{background:#1e1e1e;border-color:#3c3c3c;color:#d4d4d4}',
    'body.nb-dark h2{border-bottom-color:#3c3c3c}',
    'body.nb-dark a{color:#4fc1ff}',
    'body.nb-dark pre,body.nb-dark code{background:#2d2d2d;color:#d4d4d4}',
    'body.nb-dark pre code{background:none;padding:0}',
    'body.nb-dark table,body.nb-dark th,body.nb-dark td{border-color:#3c3c3c}',
    'body.nb-dark th{background:#2d2d2d}',
    'body.nb-dark blockquote{background:#252526;border-left-color:#4fc1ff;color:#9d9d9d}',
    '.srt-toolbar{display:flex;align-items:center;gap:12px;margin:0 0 14px}',
    '.srt-search{flex:1;max-width:380px;padding:7px 12px;border:1px solid var(--nb-border);border-radius:6px;background:var(--nb-editor);color:var(--nb-text);font:13px/1.5 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}',
    '.srt-search::placeholder{color:var(--nb-muted)}',
    '.srt-count{font-size:12px;color:var(--nb-muted)}',
    '.srt-list{list-style:none;margin:0;padding:0}',
    '.srt-item{display:grid;grid-template-columns:245px 1fr;gap:14px;padding:10px 14px;margin:0 0 8px;background:var(--nb-surface);border:1px solid var(--nb-border);border-radius:8px}',
    '.srt-item.is-hidden{display:none}',
    '.srt-meta{display:flex;flex-direction:column;gap:4px;min-width:0}',
    '.srt-idx{font-size:12px;font-weight:600;color:var(--nb-accent)}',
    '.srt-time{font:12px/1.5 "SF Mono",Menlo,Consolas,monospace;color:var(--nb-muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}',
    '.srt-text{color:var(--nb-text);line-height:1.7;white-space:pre-wrap;word-break:break-word}',
    '@media(max-width:640px){.srt-item{grid-template-columns:1fr;gap:4px}}'
  ].join('');

  function savedTheme() {
    try { return root.localStorage && root.localStorage.getItem('nb-theme'); } catch (e) { return null; }
  }
  function hostThemeDark() {
    var attr = document.documentElement && document.documentElement.getAttribute('data-theme');
    if (attr === 'dark' || attr === 'light') return attr === 'dark';
    return savedTheme() === 'dark';
  }
  function applyTheme(dark, dialog) {
    var roots = document.querySelectorAll('.nb-root');
    for (var i = 0; i < roots.length; i++) {
      roots[i].classList.toggle('nb-dark', dark);
      var btn = roots[i].querySelector('.nb-theme-btn');
      if (btn) btn.textContent = dark ? '浅色主题' : 'VS Code 深色';
    }
    if (dialog && dialog.classList) dialog.classList.toggle('nb-dark', dark);
    else if (document.body) document.body.classList.toggle('nb-dark', dark);
  }
  root.syncPreviewTheme = function (dialog) {
    if (typeof document === 'undefined') return;
    applyTheme(hostThemeDark(), dialog && dialog.classList ? dialog : (document.querySelector('.md-dialog') || null));
  };
  function initTheme(dialog) {
    if (typeof document === 'undefined') return;
    var dialogEl = dialog && dialog.classList ? dialog : null;
    applyTheme(hostThemeDark(), dialogEl);
    if (document.__nbThemeBound) return;
    document.__nbThemeBound = true;
    // 教材顶栏切换 data-theme 时同步弹窗主题，保证弹窗内容与外边距随教材主题变化
    if (typeof MutationObserver !== 'undefined' && document.documentElement) {
      new MutationObserver(function () {
        root.syncPreviewTheme(document.querySelector('.md-dialog'));
      }).observe(document.documentElement, { attributes: true, attributeFilter: ['data-theme'] });
      // 弹窗内容动态插入/替换时再同步一次，兼容旧版 preview-init.js（未显式调用 syncPreviewTheme）
      var bodyEl = (dialogEl && (dialogEl.querySelector('.md-dialog__body') || dialogEl)) || document.body;
      if (bodyEl) {
        new MutationObserver(function (records) {
          var hasNodes = false;
          for (var i = 0; i < records.length; i++) {
            if (records[i].addedNodes && records[i].addedNodes.length) { hasNodes = true; break; }
          }
          if (hasNodes) root.syncPreviewTheme(dialogEl || document.querySelector('.md-dialog'));
        }).observe(bodyEl, { childList: true });
      }
    }
    document.addEventListener('input', function (e) {
      var input = e.target && e.target.closest && e.target.closest('.srt-search');
      if (!input) return;
      var host = input.closest('.srt-root');
      if (!host) return;
      var q = input.value.trim().toLowerCase();
      var items = host.querySelectorAll('.srt-item');
      var shown = 0;
      for (var i = 0; i < items.length; i++) {
        var hit = !q || items[i].textContent.toLowerCase().indexOf(q) !== -1;
        items[i].classList.toggle('is-hidden', !hit);
        if (hit) shown++;
      }
      var count = host.querySelector('.srt-count');
      if (count) count.textContent = q ? '匹配 ' + shown + ' / ' + items.length + ' 条' : '';
    });
    document.addEventListener('click', function (e) {
      var btn = e.target && e.target.closest && e.target.closest('.nb-theme-btn');
      if (!btn) return;
      var dialogEl = btn.closest('.md-dialog');
      var rootEl = btn.closest('.nb-root');
      var dark = !(rootEl && rootEl.classList.contains('nb-dark'));
      applyTheme(dark, dialogEl && dialogEl.classList ? dialogEl : null);
      try { root.localStorage && root.localStorage.setItem('nb-theme', dark ? 'dark' : 'light'); } catch (err) {}
    });
  }

  /* 弹窗预览公共样式（所有 HTML 与 preview-init.js 共用） */
  var DIALOG_CSS = [
    '.md-dialog{position:fixed;inset:0;margin:auto;width:min(960px,94vw);max-height:86vh;border:1px solid var(--color-border,#e6e9f0);border-radius:14px;padding:0;background:var(--color-bg,#fff);color:var(--color-text,#1a2233);box-shadow:0 20px 60px var(--shadow,rgba(0,0,0,.25))}',
    '.md-dialog::backdrop{background:var(--shadow,rgba(15,23,42,.55))}',
    '.md-dialog__bar{position:sticky;top:0;display:flex;align-items:center;justify-content:space-between;gap:12px;padding:12px 20px;background:var(--color-surface,#fff);border-bottom:1px solid var(--color-border,#e6e9f0)}',
    '.md-dialog__title{font-size:14px;font-weight:600;color:var(--color-text,#1a2233);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
    '.md-dialog__actions{display:flex;align-items:center;gap:8px;flex-shrink:0}',
    '.md-dialog__open,.md-dialog__close{border:1px solid var(--color-border,transparent);border-radius:999px;padding:5px 14px;font-size:12px;font-weight:600;cursor:pointer}',
    '.md-dialog__open{background:var(--color-surface,#eef3ff);color:var(--color-accent,#3370ff)}',
    '.md-dialog__close{background:var(--color-surface,#f1f3f7);color:var(--color-text-muted,#5a6472)}',
    '.md-dialog__body{padding:20px 26px 32px;overflow:auto;max-height:calc(86vh - 52px);background:var(--color-bg,#fff);color:var(--color-text,#1a2233);font-size:15px;line-height:1.75}',
    '.md-dialog__body h1,.md-dialog__body h2,.md-dialog__body h3{margin:1.2em 0 .5em;line-height:1.35}',
    '.md-dialog__body pre{background:var(--code,#f4f6fa);color:var(--color-text,#1a2233);padding:14px;border-radius:8px;overflow:auto}',
    '.md-dialog__body code{background:var(--code,#f4f6fa);color:var(--color-text,#1a2233);padding:2px 5px;border-radius:4px;font-family:Consolas,monospace;font-size:13px}',
    '.md-dialog__body pre code{background:none;padding:0}',
    '.md-dialog__body table{border-collapse:collapse}',
    '.md-dialog__body th,.md-dialog__body td{border:1px solid var(--color-border,#e6e9f0);padding:6px 10px}',
    '.md-dialog__body img{max-width:100%}'
  ].join('');

  /* Service Worker 整页预览的基础排版样式（与弹窗、深色主题统一） */
  var PAGE_CSS = [
    '*{box-sizing:border-box}',
    'body{margin:0;background:#f6f7fb;color:#1a2233;font:16px/1.75 -apple-system,BlinkMacSystemFont,"PingFang SC","Microsoft YaHei",sans-serif}',
    '.bar{position:sticky;top:0;z-index:2;display:flex;align-items:center;gap:14px;padding:12px 24px;background:#fff;border-bottom:1px solid #e6e9f0;font-size:13px}',
    '.bar a{color:#3370ff;text-decoration:none;font-weight:600}',
    '.bar .name{color:#5a6478;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}',
    '.bar .raw{margin-left:auto;white-space:nowrap}',
    'article{max-width:900px;margin:28px auto 64px;padding:28px 34px;background:#fff;border:1px solid #e6e9f0;border-radius:14px}',
    'h1,h2,h3{line-height:1.35;margin:1.3em 0 .5em}',
    'h1{font-size:28px;margin-top:0}',
    'h2{font-size:22px;border-bottom:1px solid #e6e9f0;padding-bottom:6px}',
    'h3{font-size:18px}',
    'a{color:#3370ff}',
    'pre{background:#f4f6fa;padding:14px;border-radius:8px;overflow:auto}',
    'code{background:#f4f6fa;padding:2px 5px;border-radius:4px;font:13px/1.6 Consolas,monospace}',
    'pre code{background:none;padding:0}',
    'table{border-collapse:collapse;display:block;overflow:auto}',
    'th,td{border:1px solid #e6e9f0;padding:6px 10px}',
    'img{max-width:100%}',
    'blockquote{margin:1em 0;padding:4px 16px;border-left:3px solid #3370ff;color:#5a6478;background:#f8faff}'
  ].join('');

  root.renderNotebook = renderNotebook;
  root.renderSubtitle = renderSubtitle;
  root.highlightPython = highlightPython;
  root.NOTEBOOK_CSS = CSS;
  root.PREVIEW_DIALOG_CSS = DIALOG_CSS;
  root.PREVIEW_PAGE_CSS = PAGE_CSS;
  root.initNotebookTheme = initTheme;
})(typeof window !== 'undefined' ? window : self);
