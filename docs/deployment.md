# ProxyWatch · 代理哨兵

运行在 Linux 主机上的 Mihomo / OpenClash 监控面板。支持按策略组切换地区或固定节点、故障转移、AI 网站检测与出口采样。前端使用 Vue 3，服务端使用 FastAPI 和 SQLite。

## 快速开始

需要 Docker Compose、Python 3、OpenSSL。主机需能访问旁路由的 DNS、Mihomo 控制接口和 HTTP 代理。默认端口分别为 53、9090、7890。面板按附带规则中的中文策略组名称匹配，已有自定义分组时请先核对 `engine.py`。

1. 在项目根目录运行 `sh setup.sh`。脚本生成本地口令、会话数据库目录和专用检测凭据。请使用普通用户执行。
2. 编辑 `.env`，将 `ROUTER_IP` 替换为旁路由 IPv4 地址。`BIND_IP` 默认只监听回环地址。需要局域网访问时可改成服务器自己的内网地址。
3. 在 `secrets/mihomo` 填写控制接口密钥。在 `secrets/proxy` 分两行填写代理用户名和密码，未启用代理认证时留空。可选的 `secrets/qq` 存放本机 NapCat WebSocket 令牌，默认不通知。
4. 执行 `docker compose up -d --build`，使用服务器本机的 `http://127.0.0.1:8787` 访问，初始口令见 `secrets/admin`。默认仅监控。确认分流正确后再开启自动切换。

## 可选的旁路由集成

`apply_custom_rules.rb` 是完整的覆写示例，会替换策略组与规则并添加规则提供方。请先备份，使用订阅的 YAML 副本运行 `ruby -E UTF-8 apply_custom_rules.rb 副本.yaml`，检查差异并使用 Mihomo 校验后再决定是否接入 OpenClash 的自定义覆写。不要直接覆盖生产配置。示例按内联 proxies 和节点名称识别地区。

AI 出口检测需要在生成配置前，将 `secrets/proxywatch.keys` 安全复制至旁路由 `/etc/openclash/custom/proxywatch.keys` 并限制读取权限。本机保留配套的 `secrets/probes`，两者顺序须一致。探测身份仅用于 Cloudflare 和 IP Guide 的 HTTPS 请求。检测会向上述服务暴露代理出口 IP。网页与匿名 API 检测不能保证账号权限或模型可用性。Gemini 和反重力共用一组。

## 安全与维护

仅在可信网络使用。请勿将管理端口直接暴露到公网。推荐使用私有 HTTPS 反向代理，支持添加到主屏幕和记住设备 30 天。固定节点将暂停该组自动故障转移。切换可能影响已有连接。

在 Python 3.12 环境安装 `requirements.txt` 后，运行 `python -m unittest -v`。更新前请单独保护 `secrets/` 和 `data/`。前端第三方资源的许可见 `static/vue.LICENSE` 及 `static/lucide.LICENSE`。

## 排查与升级

- 控制接口失败时检查服务器到旁路由 TCP 9090 的连通性和 `secrets/mihomo`。HTTP 407 通常需要核实 `secrets/proxy` 两行内容。DNS 探测使用旁路由 53 端口。
- 未安装专用探测身份时，AI 诊断会提示缺少规则，基础巡检仍可工作。探测前请确认规则已加载且身份顺序匹配。API 的 401 或 403 本身不能说明地区受限。
- HTTPS 支持设备登录 30 天。退出会撤销该会话。轮换 `secrets/admin` 后执行 `docker compose restart`。HTTP 登录仅保存在当前标签页。
- 使用 `docker compose logs --tail 60` 查看启动状态。备份时先停止服务，分开保管 `data/`、`.env` 与 `secrets/`。升级时固定版本号并保留上个版本及配套数据库副本。
- 主机网络模式适用于 Linux。Web 端口为 8787，启动前确认端口空闲。程序默认只在本机回环地址提供服务，修改绑定后需重新创建容器。
