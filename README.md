<p align="center"><img src="docs/assets/banner.png" alt="ProxyWatch 代理哨兵" width="100%"></p>

<p align="center">
  <a href="https://github.com/fanluweily-sys/ProxyWatch/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/fanluweily-sys/ProxyWatch/actions/workflows/ci.yml/badge.svg"></a>
  <a href="https://github.com/fanluweily-sys/ProxyWatch/releases"><img alt="Release" src="https://img.shields.io/github/v/release/fanluweily-sys/ProxyWatch?color=1478eb"></a>
  <a href="LICENSE"><img alt="MIT" src="https://img.shields.io/badge/license-MIT-20ab88"></a>
  <img alt="Linux amd64" src="https://img.shields.io/badge/Linux-amd64-334155">
</p>

# ProxyWatch · 代理哨兵

面向 **Mihomo / OpenClash** 的自托管网络监控面板。在手机上查看哪条线路出了问题，单独切换某项服务的出口，或让面板在连续失败后尝试恢复。

[快速部署](#快速部署) · [完整配置](docs/deployment.md) · [版本记录](CHANGELOG.md) · [参与开发](CONTRIBUTING.md) · [安全说明](SECURITY.md)

## 界面预览

<table><tr><td width="75%" valign="top"><img src="docs/assets/desktop.png" alt="桌面端网络概览与延迟曲线"></td><td width="25%" valign="top"><img src="docs/assets/mobile.png" alt="手机端 AI 监控与出口信息"></td></tr></table>

截图取自实际界面，所有地址、节点和指标均为模拟数据。

## 可以做什么

| 场景 | 面板行为 |
| --- | --- |
| 网页打不开 | 分别检查国内直连、DNS、控制接口和代理入口，记录 30 天历史。 |
| 只有某项服务不通 | 按策略组选择地区或固定节点，不修改其他组共用的地区测速组。 |
| 希望自动恢复 | 默认只监控。手动启用后，连续失败才尝试切换，先预检备用线路，再验证并按需回滚。 |
| 检查 AI 服务 | 分开显示网页与匿名接口响应。GPT、Gemini、Muse、Grok、Claude 各自分组，反重力归入 Gemini。 |
| 判断出口稳定性 | 对照三次出口采样，显示 IP、地区、ASN、平均耗时与极差。 |
| 手机使用 | 自适应深浅色、主屏幕图标、HTTPS 记住设备及可选的 NapCat 通知。 |

## 快速部署

准备 Linux 主机、Docker Compose、Git、Python 3 和 OpenSSL。以普通用户执行以下命令。

```sh
git clone https://github.com/fanluweily-sys/ProxyWatch.git
cd ProxyWatch
sh setup.sh
```

1. 在 `.env` 中把 `ROUTER_IP` 改成旁路由 IPv4 地址。`BIND_IP` 默认是 `127.0.0.1`，局域网访问可改为服务器自己的内网地址。
2. 将 Mihomo 控制密钥写入 `secrets/mihomo`。代理需要认证时，把用户名与密码分两行写入 `secrets/proxy`。
3. 核对 [策略组与探测配置](docs/deployment.md)。内置模板按 13 个中文策略组工作，**不要直接覆盖现有路由配置**。

从源码启动并查看初始管理口令。

```sh
docker compose up -d --build
docker compose ps
cat secrets/admin
```

在主机上打开 `http://127.0.0.1:8787`。远程使用建议通过私有 HTTPS 反向代理访问。请勿将面板直接暴露到公网。

### 使用预构建镜像

完成相同的初始化后，可在 `.env` 追加 `PROXYWATCH_IMAGE=ghcr.io/fanluweily-sys/proxywatch:v1.0.0`，然后执行以下命令。

```sh
docker compose pull
docker compose up -d --no-build
```

## 故障转移如何工作

```mermaid
flowchart LR
    A[定时巡检] --> B{直连、DNS 和控制接口正常吗？}
    B -->|否| C[记录异常并暂停切换]
    B -->|是| D[双目标检测各策略组]
    D --> E{允许自动切换且连续失败？}
    E -->|否| F[继续观察]
    E -->|是| G[预检候选线路]
    G -->|通过| H[切换并复测]
    H -->|失败| I[尝试回滚]
    H -->|成功| J[进入冷却期]
```

AI 网站的登录要求、验证页和限流提示仅供诊断。它们不会单独触发换线，也无法证明某个账号具备模型使用权限。固定具体节点后，该组暂停自动切换。

## 许可

项目采用 [MIT License](LICENSE)。前端第三方资源保留 [Vue](static/vue.LICENSE) 和 [Lucide](static/lucide.LICENSE) 的原始许可。
