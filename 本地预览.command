#!/bin/bash
# 双击本文件启动本地预览服务，使 .md / .srt / .ipynb 与 GitHub Pages 一样走预览渲染。
# 说明：浏览器在 file:// 下会禁止 fetch 本地文件，也无法注册 Service Worker，
#       因此直接双击 index.html 只能看到源码；通过本地 HTTP 访问即可正常预览。
cd "$(dirname "$0")" || exit 1

PORT="${PORT:-8765}"
while lsof -nP -iTCP:"$PORT" -sTCP:LISTEN >/dev/null 2>&1; do
  PORT=$((PORT + 1))
done

URL="http://127.0.0.1:${PORT}/index.html"
echo "本地预览地址：$URL"
echo "在浏览器关闭前请保持本窗口开启；按 Control+C 停止服务。"

if [ "${NO_OPEN:-0}" != "1" ]; then
  ( sleep 1; open "$URL" ) >/dev/null 2>&1 &
fi
exec python3 -m http.server "$PORT" --bind 127.0.0.1
