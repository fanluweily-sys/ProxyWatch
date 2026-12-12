#!/bin/sh
set -eu
umask 077
mkdir -p data secrets
if [ ! -e .env ]; then
  sed -e "s/^APP_UID=.*/APP_UID=$(id -u)/" -e "s/^APP_GID=.*/APP_GID=$(id -g)/" .env.example >.env
fi
if [ ! -s secrets/admin ]; then openssl rand -hex 16 >secrets/admin; fi
for name in mihomo proxy qq; do touch "secrets/$name"; done
if [ ! -e secrets/probes ] && [ ! -e secrets/proxywatch.keys ]; then
python3 - <<'PY'
import json,secrets,pathlib
keys={name:secrets.token_hex(24) for name in ['🧠 GPT','✨ Gemini','🎨 Muse','🚀 Grok','🟠 Claude','🤖 AI 服务','🚀 节点选择']}
pathlib.Path('secrets/probes').write_text(json.dumps(keys,ensure_ascii=False))
pathlib.Path('secrets/proxywatch.keys').write_text(''.join(f'{n}:{k}\n' for n,k in keys.items()))
PY
fi
