# Harbor egress 响应头与建连超时

适用于 Linux AMD64 的 Harbor Docker 执行节点。非流式 HTTP 模型调用在上游等待期间需要足够的响应头读取时间。新版 sidecar 将 GOST 的 `readTimeout` 写入 handler metadata，将 `dialTimeout` 写入 service metadata。原镜像中的 sniffing、allowlist 和 nftables 规则继续由原策略脚本管理。

| Harbor runner 环境变量 | 默认 | 允许范围 |
| --- | --- | --- |
| `EGRESS_CONTROL_READ_TIMEOUT` | `300s` | `1s` 到 `3600s` |
| `EGRESS_CONTROL_DIAL_TIMEOUT` | `60s` | `1s` 到 `120s` |

在启动 Harbor 的进程环境中设置，例如 `export EGRESS_CONTROL_READ_TIMEOUT=120s`。也可通过 Harbor 的 Compose 任务环境传入。使用无前导零的正整数，带小写 `s` 后缀。sidecar 遇到无效值会在设置就绪标志前退出。读取超时针对明文 HTTP 响应头，整次推理和客户端仍有各自的时间限制。

Harbor 停止 trial 时，从当前 sidecar 最近 4096 行日志中按连接 ID 配对超时和流量记录，将摘要写入 trial 日志。记录包含 `phase=response_headers` 或 `phase=dial`、生效配置、连接总耗时（毫秒）和双向字节数。容器被提前移除或日志已轮转时，摘要可能缺失。

## 准备镜像

在仓库根目录执行，使用本地 Docker Buildx、Python 3 和[清单](./release.json)中的基础 sidecar。该基础镜像在[原离线包清单](../../../../deliverables/autoeval-runtime-images-20261124/manifest.json)中有登记。现场曾使用的 `b1e6760734a9e6f6` 标签与构建基础不同。请按完整 ID 核对。

```sh
python3 deploy/executors/harbor/egress/build_sidecar.py
docker save -o harbor-egress-timeouts-v1-amd64.tar autoeval/harbor-egress:timeouts-v1-amd64
```

脚本先检查基础镜像 ID，再校验构建结果并赋予新标签。跨网部署可将归档传入目标节点，执行 `docker load -i harbor-egress-timeouts-v1-amd64.tar`。平台预置 helper 会按完整 ID 校验目标节点上的镜像。

DeepSWE e968d1b 执行模板使用 [issue 38 的固定基础镜像](../../deepswe/e968d1b/release.json)。核对基础镜像后构建派生 runner，并记录本次构建的完整 ID。

```sh
test "$(docker image inspect -f '{{.Id}}' autoeval/deepswe:offline-e968d1b-issue38-v1)" = sha256:31bd3acc6fdb13a9893b7570a511e4bdc9e4b6aed66a1dc674c1113cf72b0d17
docker build --network none --pull=false -f deploy/executors/harbor/egress/Dockerfile.runner \
  -t autoeval/deepswe:offline-e968d1b-egress-v1 deploy/executors/harbor/egress
docker image inspect -f '{{.Id}}' autoeval/deepswe:offline-e968d1b-egress-v1
```

使用 f59cb89 源码的 R13 模板按 [R13 发布与回滚](../../../../docs/deepswe-task-deployment.md#r13-发布与回滚)构建。两条路径都会修补 runner 实际导入的 Harbor 与 Compose 文件。新 runner 按完整 ID 启动预置 sidecar。

## 切换与回退

将新版 [预置 helper](../r13-harbor-rootless-docker.sh) 以 0700 安装为 `autoeval-rootless-docker-egress-v1`，与原 `autoeval-rootless-docker` 同目录。保留原 helper、执行镜像、sidecar 和执行模板。使用独立任务 daemon 的节点需在宿主引擎预置 sidecar 和 Alpine 内核探测镜像。共享 daemon 的节点需将 sidecar 导入 Harbor 实际连接的引擎。

在维护窗口将执行模板的 runner `image_id` 和 `rootless_docker_helper`（如使用）一起切换，并检查现场挂载是否遮盖 runner 内的 Harbor 模块或 Compose 文件。回退时恢复原模板，已冻结的在途任务仍需对应版本的 helper 与镜像。

## 本地回归

在具备 nftables 的 Linux AMD64 测试引擎预置 `python:3.12-slim`、探测镜像及新版 sidecar，从仓库根目录运行。下面的 runner 只通过 Docker socket 操作本地测试引擎，模拟服务和客户端使用临时内部网络。

```sh
docker run --rm --network none -v /var/run/docker.sock:/var/run/docker.sock \
  -v "$PWD/deploy/executors/harbor/egress/verify.py:/tmp/verify.py:ro" --entrypoint python \
  autoeval/deepswe:offline-e968d1b-egress-v1 /tmp/verify.py
```

脚本通过 Harbor 的启动和停止入口检查默认配置下 1 秒和 18 秒响应均返回 HTTP 200、allowlist 与 no-network 拒绝未授权请求、读取与建连分别在指定时限失败，以及 trial 日志中的时间和字节数。整个回归使用模拟模型端点。
