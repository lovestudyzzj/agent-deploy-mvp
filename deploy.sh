#!/usr/bin/env bash
# CD 部署脚本：服务器上由 CI 通过 SSH 调用，也可在本机演练
# 做的事：拉新镜像 → 重启容器 → 健康检查 → 失败自动回滚到旧镜像
# 用法：
#   生产：GHCR_TOKEN=xxx ./deploy.sh
#   本机演练：IMAGE=agent-triage-mvp:local PORT=8001 ./deploy.sh
set -euo pipefail

cd "$(dirname "$0")"
IMAGE="${IMAGE:-ghcr.io/lovestudyzzj/agent-triage-mvp:latest}"
PORT="${PORT:-8000}"
export IMAGE PORT
COMPOSE="docker compose -f docker-compose.prod.yml"

echo "== 1. 登录 GHCR（仅当提供了 GHCR_TOKEN）=="
if [ -n "${GHCR_TOKEN:-}" ]; then
  echo "$GHCR_TOKEN" | docker login ghcr.io -u "${GHCR_USER:-lovestudyzzj}" --password-stdin
else
  echo "未设 GHCR_TOKEN，跳过登录（公开镜像或本地镜像可直接拉）"
fi

echo "== 2. 记住当前正在运行的镜像，供失败回滚 =="
OLD_IMAGE=$(docker ps --filter "label=com.docker.compose.project=agent-deploy-mvp" \
  --filter "label=com.docker.compose.service=agent" --format '{{.Image}}' | head -1 || true)
echo "当前镜像: ${OLD_IMAGE:-（无运行中的容器）}"

echo "== 3. 拉取新镜像：$IMAGE =="
if [[ "$IMAGE" == *:local ]]; then
  echo "本地镜像，跳过 pull"
else
  $COMPOSE pull || { echo "拉镜像失败，保留旧容器"; exit 1; }
fi

echo "== 4. 用新镜像重启容器 =="
$COMPOSE up -d --force-recreate

echo "== 5. 健康检查（最多 20 秒）=="
OK=0
for _ in $(seq 1 10); do
  if curl -fsS "http://127.0.0.1:${PORT}/health" >/dev/null 2>&1; then
    OK=1
    break
  fi
  sleep 2
done

if [ "$OK" = "1" ]; then
  echo "部署成功 ✅"
  $COMPOSE ps
  curl -s "http://127.0.0.1:${PORT}/metrics"; echo
else
  echo "健康检查失败，回滚到旧镜像：${OLD_IMAGE:-（无）}"
  if [ -n "$OLD_IMAGE" ]; then
    IMAGE="$OLD_IMAGE" $COMPOSE up -d --force-recreate
  fi
  exit 1
fi
