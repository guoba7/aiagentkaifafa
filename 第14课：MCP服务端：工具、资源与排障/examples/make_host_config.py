"""Generate a local stdio configuration; does not modify any host application."""
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
config={'mcpServers':{'lesson14-readonly':{'command':sys.executable,
        'args':[str(ROOT/'examples/server.py')],'env':{'PYTHONUTF8':'1'}}}}
target=ROOT/'mcp-config.local.json'
target.write_text(json.dumps(config,ensure_ascii=False,indent=2),encoding='utf-8')
print('本机配置已生成:',target)
print('仅供支持mcpServers/stdio结构的宿主参考；未改动任何桌面助手。')
