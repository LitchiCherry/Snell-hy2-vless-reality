# Rkit · Snell / Hysteria2 / VLESS REALITY

Rkit 是一个面向 Linux VPS 的中文交互式管理脚本。可以只装一个协议，也可以在同一台机器上运行三个协议。每个协议使用独立的 sing-box 可执行文件、配置和 systemd 服务，改端口、更新核心或重启时只操作选中的节点。

**管理脚本 v2.2.5** · [定制核心 sing-box 1.14.12-rkit.1](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/sing-box-1.14.12-rkit.1) · [自动测试](https://github.com/LitchiCherry/Snell-hy2-vless-reality/actions/workflows/mirror-cores.yml)

## 服务器地址识别

新建节点时优先读取 SSH 连接的服务器端公网 IP，再查本机路由选用的公网源地址。仅检测到非公网路由时，若安装了 curl，会通过 HTTPS 向 ipify 查询出口 IP，不发送节点凭据。设置环境变量 RKIT_NO_IP_LOOKUP=1 可跳过外部查询。检测成功时显示公网 IP，回车确认，失败时按回车重新检测或输入服务器公网 IP、域名。新装 HY2 使用 www.bing.com 作为自签证书名称和 SNI。已有节点保留原证书和名称。

出口 IP 可能与入站地址不同，特别是 NAT、多网卡和端口映射环境。可用协议子菜单「3 修改 → 3 客户端连接地址」更正。已有节点和域名不会自动覆盖。

## 从旧版升级

**请保留独立的 SSH 登录通道。** 首先记录客户端公网地址和现有端口。旧版 HY2 已开启跳跃时，先核对专用表没有其他程序的规则，再用旧版关闭跳跃。更新管理脚本后，逐个进入已托管协议的 **4 更新核心**，选择原协议版本。每次只重启当前节点，确认可用后再升级下一个。旧服务在升级前仍按原权限运行。

外部 Snell 可继续独立使用。选择 10 迁移时需要手动提供旧协议版本，Rkit 不执行旧程序探测版本。不会自动迁移或替换外部服务。

## 快速开始

已在 Ubuntu Server 24.04 amd64 的临时测试机验证。适用于使用 systemd 247+ 的 Linux，支持 amd64、arm64、386 和 armv7。请使用 root 账户，准备好 Python 3.8+、curl 和 ss（iproute2）。Hysteria2 另需 OpenSSL，客户端来源限制和端口跳跃还需 nftables。缺少依赖时请使用系统包管理器安装。

[下载 v2.2.5 管理包及校验文件](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/v2.2.5)。管理包包含脚本、资源清单、文档和测试。首次安装协议时仍需联网获取对应架构的核心。

在 VPS 上执行以下命令，下载固定版本的 [proxy.py](proxy.py) 并按此处固定的 SHA-256 校验。脚本以 root 权限运行，请先审阅源码。独立保存可信摘要，避免仅依赖下载目录中的校验文件。

```bash
(
  set -e
  dir=$(mktemp -d)
  cd "$dir"
  url=https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/v2.2.5
  curl -fsSL "$url/proxy.py" -o proxy.py
  echo '4eae098478270168af6ddbf32873b8216af16d10f88e2bf8468e205f2cac87e8  proxy.py' | sha256sum -c -
  python3 -I proxy.py
)
```

首次进入菜单时自动安装到 `/usr/local/bin/Rkit`。此时尚未创建节点。选择协议，再选 **1 安装**，按提示设置端口和连接地址。以后登录 VPS 直接输入以下命令，注意大写 R。

```bash
Rkit
```

- 查看节点状态用 `Rkit --status`，查看脚本版本用 `Rkit --version`。
- 更新管理脚本可重新执行上面的下载命令。已有同名第三方程序时会拒绝覆盖。若 PATH 未包含安装目录，请使用完整路径。
- 从旧版升级后，已有节点可在各自子菜单选 **11 同步防火墙**。更新脚本不会自动迁移旧服务或替换节点核心。

## 协议选择

| 主菜单 | 入站端口 | 特点 |
| --- | --- | --- |
| 1 Snell V5/V6 | TCP | 默认 V6，可选 default 或 unshaped。V5 兼容 V4 TCP，不支持 V5 QUIC Proxy Mode |
| 2 Hysteria2 | UDP | 自动生成自签证书，无需自有域名。可启用 Salamander 和端口跳跃 |
| 3 VLESS REALITY | TCP | 使用 XTLS Vision，自动生成 UUID 和密钥对。需选择合适的目标站点，无需自有域名或证书 |
| 4 节点配置导出 | — | 选择单个节点或全部托管节点，输出客户端配置 |
| 5 BBR 加速管理 | — | 查看、开启或关闭系统默认 TCP BBR |
| 6 清理 Rkit 节点 | — | 选择托管节点卸载并保留备份 |
| 7 已开放端口查询 | — | 只读查看本机监听、UFW、firewalld、nftables 和 iptables 规则 |
| 0 退出 | — | 退出菜单，已运行的服务保持运行 |

每个协议可托管一个节点。请选择互不冲突的端口，脚本也会检查已停止节点的预留端口和 HY2 跳跃范围。

### BBR 加速管理

主菜单选 **5**，再选 **1 查询状态**、**2 开启原版 BBR + FQ**、**3 关闭** 或 **0 返回**。查询只读取当前默认算法、默认队列、内核已注册算法与 Rkit 持久化设置。需要 sysctl（Ubuntu 的 procps 包），加载模块时还需要 modprobe（kmod）。

BBR 作用于整台 VPS 的 TCP 默认设置，速度变化取决于网络条件。已有连接和监听器可能保留原算法。HY2 的 UDP 入站不直接使用 TCP BBR。脚本调整系统默认队列，不强制替换现有网卡队列，不重启服务或更换内核。

参考 [vasma](https://github.com/mack-a/v2ray-agent) 推荐的原版 BBR + FQ 组合，由 Rkit 本地实现。确认开启后，必要时尝试加载 tcp_bbr 和 sch_fq。Rkit 在 /etc/sysctl.d/99-zz-rkit-bbr.conf 记录算法和队列的原值及目标值。关闭时恢复原队列和原非 BBR 算法，恢复到原值时删除该文件。若系统原本已启用 BBR，首次关闭优先选 cubic，其次选 reno。关闭不会卸载内核模块。其他启动配置可能覆盖设置，重启后请再次查询。

### 节点管理

| 选项 | 操作 | 选项 | 操作 |
| --- | --- | --- | --- |
| 1 | 安装 | 6 | 备份当前节点 |
| 2 | 导出节点配置 | 7 | 从备份恢复 |
| 3 | 修改端口、认证信息、地址或协议设置 | 8 | 卸载当前节点并保留备份 |
| 4 | 更新固定核心或切换 Snell 版本 | 9 | 配置 HY2 端口跳跃 |
| 5 | 启停、重启、查看状态和日志 | 10 | 显式迁移支持的旧服务 |
| 0 | 返回 | 11 | 重新同步当前节点的防火墙规则 |

迁移前请保留独立的 SSH 登录方式。选项 10 支持旧版托管节点和脚本能识别的标准外部 Snell 安装。遇到自定义布局时请先核对配置，切勿直接删除旧服务。

### 导出到客户端

主菜单选 **4**，选择节点后可输出 Mihomo YAML、Loon 单行文本、两者一起，或 HY2 / REALITY 分享 URI。复制到对应客户端的代理配置中。Snell V6 不提供 Loon 导出，可使用支持 V6 的 Mihomo 或将节点切换到 V5。

导出结果含连接凭据，请勿公开截图或粘贴到 Issue。HY2 请保留证书指纹和 SNI，REALITY 客户端只需要公钥。

HY2 使用自动拥塞控制。导出的证书指纹与服务器证书匹配。

## 防火墙与云安全组

新装节点默认允许所有来源，仍要求节点认证。迁移、升级和恢复会沿用已有的来源设置。可通过 **3 修改 → 5 客户端来源限制** 填写 IP 或 CIDR，多个地址用英文逗号分隔，输入 all 可取消限制。

来源限制由独立 nftables 输入链和 sing-box 路由共同执行。系统防火墙中的放行项仍按端口添加，请同时在云安全组限制来源。代理出站默认拒绝私网、回环、链路本地和常见云元数据地址。此策略可能影响访问自建内网服务。

| 本机环境 | 处理方式 |
| --- | --- |
| UFW | 通过注释标记规则，遇到已有同端口规则时保留并提示核对 |
| firewalld | 分别处理运行时与永久规则。多个活动区域时提示手动核对 |
| 原生 iptables / ip6tables、受支持的 nftables 单一 inet 输入链 | 添加带标记的运行时规则。服务启动时同步，手动重载防火墙后用选项 11 检查并同步 |
| 未启用防火墙或规则结构无法识别 | 不主动启用防火墙。遇到复杂规则或多个管理器冲突时请手动检查 |

脚本在配置目录单独记录规则归属，改端口或卸载时按记录清理。不会清空规则集或关闭防火墙。启动前同步，停服后清理当前节点的放行规则。网络同步失败会阻止启动，修改失败会尝试恢复备份。专用表内容发生外部变化时保留现场，检查日志及规则归属后再用选项 11 同步。

**云安全组需自行配置。** Snell 和 REALITY 放行所选 TCP 端口，HY2 放行所选 UDP 主端口。开启 HY2 跳跃后还需在云安全组允许整个 UDP 跳跃范围。本机通过专用 nftables 表 `inet shv_hy2` 将流量重定向至主端口，INPUT 链按主端口放行。

如果节点显示运行但客户端无法连接，先用 `Rkit --status` 和子菜单 5 核对服务、日志及端口，再检查防火墙前置拒绝规则、云安全组和客户端地址。HY2 还需确认网络允许 UDP。

## 权限与备份

每个服务由 systemd 分配独立非 root 用户，仅读取自身运行凭据。管理器及防火墙钩子需要 root。安装、修改和迁移结束时不打印密码，明确确认导出后才显示。HY2 优先使用支持指纹验证的客户端；不支持固定指纹时不要关闭证书检查。

新备份只包含节点数据和必要的证书密钥。独立校验索引位于 /etc/shv-proxy/.snapshots/，异地备份需同时保管该目录，限制访问权限。恢复会验证数据，使用校验后的固定核心重新生成配置和服务。旧版未登记校验值的备份保留，但不能自动恢复。校验索引不能防御已掌握主机 root 权限的攻击者。

## 构建与安全验证

基于 sing-box 1.14.12 的 [定制构建](ci/build-core.sh) 更新依赖并仅启用需要的特性。归档和对应源码按 SHA-256 固定。四个架构的模块清单随核心发布。对照 2026-12-16 的 Go 公告库快照，原报告的 38 条依赖版本匹配均未再命中。此结果不涵盖之后的公告或未知问题。

## 文件与验证

- 配置位于 `/etc/shv-proxy/<协议>/`，核心位于 `/usr/local/lib/shv-proxy/<协议>/`，备份位于 `/var/backups/shv-proxy/<协议>/`。协议目录名为 snell、hy2、reality。备份含敏感信息，请妥善保管。
- 服务名为 `shv-snell.service`、`shv-hy2.service` 和 `shv-reality.service`。
- 下载的核心归档按 [资源清单](assets.lock.json) 校验 SHA-256。上游来源、对应源码和许可见 [第三方声明](THIRD_PARTY_NOTICES)。

在仓库根目录运行单元测试。单元测试模拟系统命令。CI 另在一次性 Ubuntu 24.04 主机运行真实服务测试，请勿在生产机执行 tests/systemd_smoke.py。VPS 的网络策略和公网连通性需在部署后单独验证。

```bash
python3 -m unittest discover -s tests -v
```

[集成测试](tests/integration.py) 使用实际 sing-box 进程验证本地代理流量与服务隔离。完整流程见 [GitHub Actions 工作流](.github/workflows/mirror-cores.yml)。
