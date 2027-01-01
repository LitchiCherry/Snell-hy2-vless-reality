# Rkit · Snell / Hysteria2 / VLESS REALITY

Rkit 是一个面向 Linux VPS 的中文交互式管理脚本。可以只装一个协议，也可以在同一台机器上运行三个协议。每个协议使用独立的 sing-box 可执行文件、配置和 systemd 服务，改端口、更新核心或重启时只操作选中的节点。

**管理脚本 v2.2.17** · [定制核心 sing-box 1.14.13-rkit.1](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/sing-box-1.14.13-rkit.1) · [自动测试](https://github.com/LitchiCherry/Snell-hy2-vless-reality/actions/workflows/mirror-cores.yml)

## 一键运行

在 Linux VPS 的 root 终端执行以下命令，下载固定版本的 [proxy.py](proxy.py) 并按此处固定的 SHA-256 校验。脚本以 root 权限运行，请先审阅源码。独立保存可信摘要，避免仅依赖下载目录中的校验文件。

```bash
(
  set -e
  dir=$(mktemp -d)
  cd "$dir"
  url=https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/download/v2.2.17
  curl -fsSL "$url/proxy.py" -o proxy.py
  echo '00310cfff63fe976629365a84ae2e441a84d47ca93d6cb2453e7c60fa008228e  proxy.py' | sha256sum -c -
  python3 -I proxy.py
)
```

## 参考项目与来源

| 功能 | 参考来源 | Rkit 中的用途 |
| --- | --- | --- |
| Snell | [yaog6700-bit/snell-v6](https://github.com/yaog6700-bit/snell-v6) | 参考 Snell 安装交互和 20 位随机 PSK |
| Hysteria2 | [YGKKK sing-box-yg](https://github.com/yonggekkk/sing-box-yg) · [Hysteria-yg](https://github.com/yonggekkk/Hysteria-yg) | 参考无自有域名的自签证书、www.bing.com SNI 与 UDP 跳跃 |
| VLESS REALITY | [mack-a/v2ray-agent（vasma）](https://github.com/mack-a/v2ray-agent) | 参考无自有域名的 TCP + REALITY + XTLS Vision 配置和客户端字段 |
| BBR + FQ | [vasma](https://github.com/mack-a/v2ray-agent) · [ylx2016/Linux-NetSpeed](https://github.com/ylx2016/Linux-NetSpeed) | 参考推荐的 BBR 与 FQ 组合 |
| 核心与客户端 | [sing-box](https://github.com/SagerNet/sing-box) · [Mihomo 文档](https://wiki.metacubex.one/config/proxies/) · [Loon 节点文档](https://nsloon.app/docs/Node/) | 服务端使用 sing-box，节点导出按客户端字段生成 |

上述脚本和文档仅供参考。Rkit 安装所需的管理脚本、四架构核心、源码和构建依赖都由本仓库的 Releases 提供。核心对应源码、修改和许可见 [第三方声明](THIRD_PARTY_NOTICES)。

## 服务器地址识别

新建节点时优先读取 SSH 连接的服务器端公网 IP，再查本机路由选用的公网源地址。仅检测到非公网路由时，若安装了 curl，会通过 HTTPS 向 ipify 查询出口 IP，不发送节点凭据。设置环境变量 RKIT_NO_IP_LOOKUP=1 可跳过外部查询。检测成功时显示公网 IP，回车确认，失败时按回车重新检测或输入服务器公网 IP、域名。新装 HY2 使用 www.bing.com 作为自签证书名称和 SNI。已有节点保留原证书和名称。

出口 IP 可能与入站地址不同，特别是 NAT、多网卡和端口映射环境。首次安装时可拒绝识别结果，再手动输入实际入站地址。已有节点的地址会保留。

## 从旧版升级

**请保留独立的 SSH 登录通道。** 首先记录客户端公网地址和现有端口。旧版 HY2 已开启跳跃时，先核对专用表没有其他程序的规则，再用旧版关闭跳跃。更新管理脚本后，逐个进入已托管协议的 **4 更新核心**，选择原协议版本。每次只重启当前节点，确认可用后再升级下一个。旧服务在升级前仍按原权限运行。

外部 Snell 可继续独立使用。外部或早期版本的节点请用原工具管理。

## 快速开始

菜单以 0 返回。安装或修改时，标有「0 取消」的输入可取消当前操作。无效值会在原步骤提示重输。安装先显示摘要，只确认一次是否部署。修改节点时，有效输入会直接保存。新装节点会检查服务已运行并开启开机启动。HY2 要关闭端口跳跃时，请在 HY2 跳跃菜单明确选择关闭。

已在 Ubuntu Server 24.04 amd64 的临时测试机验证。适用于使用 systemd 247+ 的 Linux，支持 amd64、arm64、386 和 armv7。请使用 root 账户，准备好 Python 3.8+、curl 和 ss（iproute2）。Hysteria2 另需 OpenSSL，客户端来源限制和端口跳跃还需 nftables。缺少依赖时请使用系统包管理器安装。

[下载 v2.2.17 管理包及校验文件](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/v2.2.17)。管理包包含脚本、资源清单、文档和测试。在线安装会从本仓库获取对应架构的核心。离线部署见下方说明。

主菜单会用边框单独显示协议状态。在支持颜色的终端中，运行中的状态文字为绿色。设置 NO_COLOR 可关闭颜色。

首次进入菜单时自动安装到 `/usr/local/bin/Rkit`。此时尚未创建节点。选择协议，再选 **1 安装**，按提示设置端口和连接地址。以后登录 VPS 可输入 `rkit` 或 `Rkit`，两条命令打开同一个菜单。

```bash
rkit
```

- 查看节点状态用 `Rkit --status`，查看脚本版本用 `Rkit --version`。
- 更新管理脚本可重新执行[一键运行命令](#一键运行)。已有同名第三方程序时会拒绝覆盖。若 PATH 未包含安装目录，请使用完整路径。
- 从旧版升级后，兼容的已有节点会更新服务钩子，现有服务继续运行。如使用 UFW，可在主菜单 **7 防火墙管理 → 3 删除 UFW 放行端口** 按编号删除选定规则。管理脚本更新与节点核心更新是独立操作。

## 协议选择

| 主菜单 | 入站端口 | 特点 |
| --- | --- | --- |
| 1 Snell V5/V6 | TCP | 随机 PSK 使用 20 位英文字母和数字。 默认 V5，V6 可选 default 或 unshaped。V5 兼容 V4 TCP，不支持 V5 QUIC Proxy Mode |
| 2 Hysteria2 | UDP | 自动生成自签证书，无需自有域名。安装时可启用 Salamander 并填写 UDP 跳跃范围 |
| 3 VLESS REALITY | TCP | 使用 XTLS Vision，自动生成 UUID 和密钥对。需选择合适的目标站点，无需自有域名或证书 |
| 4 查看节点配置 | — | 选择单个节点或全部托管节点，直接输出 Mihomo 和 Loon 配置，完成后退出菜单 |
| 5 BBR 加速管理 | — | 查看、开启或关闭系统默认 TCP BBR |
| 6 删除已部署节点 | — | 选择托管节点，取消开机启动并删除配置，保留备份 |
| 7 防火墙管理 | — | 查询 UFW 规则，添加 TCP/UDP 放行，按编号删除放行规则；选项 4 查看端口现状，显示本机监听和其他防火墙规则 |
| 8 卸载本脚本服务并删除所有节点 | — | 两次确认后删除所有 Rkit 节点及快捷命令，保留备份和外部服务 |
| 0 退出 | — | 退出菜单，已运行的服务保持运行 |

每个协议可托管一个节点。请选择互不冲突的端口，脚本也会检查已停止节点的预留端口和 HY2 跳跃范围。

### BBR 加速管理

主菜单选 **5** 后即显示当前状态和开机设置。可选 **1 刷新状态**、**2 开启原版 BBR + FQ**、**3 关闭** 或 **0 返回**。查询只读取当前默认算法、默认队列、内核已注册算法与 Rkit 持久化设置。需要 sysctl（Ubuntu 的 procps 包），加载模块时还需要 modprobe（kmod）。

BBR 作用于整台 VPS 的 TCP 默认设置，速度变化取决于网络条件。已有连接和监听器可能保留原算法。HY2 的 UDP 入站不直接使用 TCP BBR。脚本调整系统默认队列，不强制替换现有网卡队列，不重启服务或更换内核。

参考 [vasma](https://github.com/mack-a/v2ray-agent) 推荐的原版 BBR + FQ 组合，由 Rkit 本地实现。确认开启后，必要时尝试加载 tcp_bbr 和 sch_fq。Rkit 在 /etc/sysctl.d/99-zz-rkit-bbr.conf 记录算法和队列的原值及目标值。关闭时恢复原队列和原非 BBR 算法，并保存关闭状态。若系统原本已启用 BBR，首次关闭优先选 cubic，其次选 reno。关闭不会卸载内核模块。设置后会启用 rkit-bbr.service，在开机加载系统 sysctl 后应用保存的值。

### 节点管理

| 选项 | 操作 | 选项 | 操作 |
| --- | --- | --- | --- |
| 1 | 安装 | 6 | 备份当前节点 |
| 2 | 查看节点配置 | 7 | 从备份恢复 |
| 3 | 修改端口、认证信息、来源 IP 限制或协议设置 | 8 | 取消开机启动并删除当前节点配置，保留备份 |
| 4 | 更新固定核心或切换 Snell 版本 | 9 | 配置 HY2 端口跳跃（仅 HY2） |
| 5 | 启停、重启、查看状态和日志 | 9 或 10 | 同步节点网络规则（HY2 为 10） |
| 0 | 返回 | | |

### 导出到客户端

安装成功后会直接显示 Mihomo YAML 和 Loon 节点文本。主菜单选 **4** 再选择节点，或在协议菜单选 **2**，会显示两种配置并退出菜单。Snell V6 的 Loon 导出不受支持，可将节点切到 V5。

导出结果含连接凭据，请勿公开截图或粘贴到 Issue。HY2 请保留证书指纹和 SNI，REALITY 客户端只需要公钥。

HY2 使用自动拥塞控制。导出的证书指纹与服务器证书匹配。

## 防火墙与云安全组

安装时可填写来源 IP 或 CIDR，多个地址用英文逗号分隔。回车或输入 all 表示允许所有来源，节点认证仍然必需。已安装节点可通过 **3 修改 → 3 修改访问来源 IP 限制** 调整。

来源限制由独立 nftables 输入链和 sing-box 路由共同执行。如需开放端口，可以按端口和协议主动添加本机入站放行。云安全组单独管理。代理出站默认拒绝私网、回环、链路本地和常见云元数据地址。此策略可能影响访问自建内网服务。

| 本机环境 | 处理方式 |
| --- | --- |
| UFW | 通过注释标记规则，遇到已有同端口规则时保留并提示核对 |
| firewalld | 分别处理运行时与永久规则。多个活动区域时提示手动核对 |
| 原生 iptables / ip6tables、受支持的 nftables 单一 inet 输入链 | 添加带标记的运行时规则，系统重启或防火墙重载后请核对 |
| 未启用防火墙或规则结构无法识别 | 不主动启用防火墙。遇到复杂规则或多个管理器冲突时请手动检查 |

节点安装、修改、启停和卸载流程不自动添加或删除入站放行规则。在主菜单 **7 防火墙管理** 可查询和主动添加规则。添加的规则独立于节点，卸载节点后可通过对应系统防火墙工具调整。旧版创建的规则保留。使用 UFW 时可在防火墙菜单按编号删除选中的规则。HY2 跳跃和节点来源限制由独立的网络规则负责。

**云安全组需自行配置。** Snell 和 REALITY 放行所选 TCP 端口，HY2 放行所选 UDP 主端口。开启 HY2 跳跃后还需在云安全组允许整个 UDP 跳跃范围。本机通过专用 nftables 表 `inet shv_hy2` 将流量重定向至主端口，INPUT 链按主端口放行。

如果节点显示运行但客户端无法连接，先用 `Rkit --status` 和子菜单 5 核对服务、日志及端口，再检查防火墙前置拒绝规则、云安全组和客户端地址。HY2 还需确认网络允许 UDP。

## 权限与备份

每个服务由 systemd 分配独立非 root 用户，仅读取自身运行凭据。管理器及防火墙钩子需要 root。安装成功和查看节点配置会显示客户端凭据，操作时请勿共享终端画面。HY2 优先使用支持指纹验证的客户端；不支持固定指纹时不要关闭证书检查。

新备份只包含节点数据和必要的证书密钥。独立校验索引位于 /etc/shv-proxy/.snapshots/，异地备份需同时保管该目录，限制访问权限。恢复会验证数据，使用校验后的固定核心重新生成配置和服务。旧版未登记校验值的备份保留，但不能自动恢复。校验索引不能防御已掌握主机 root 权限的攻击者。

## 发布资源与离线使用

[最新版脚本](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/latest)与[固定核心资源](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/sing-box-1.14.13-rkit.1)都在本仓库。固定核心发布需要保留，安装程序会校验四种架构核心归档的 SHA-256。已部署节点可在协议子菜单中选择「内核更新/切换」，更新失败时恢复原核心。旧版核心归档用于现有安装和回滚。

离线部署时，将安装脚本和对应架构的核心归档复制到 VPS，在已安装系统工具的前提下执行：

```bash
SHV_ASSET_DIR=/path/to/local/assets RKIT_NO_IP_LOOKUP=1 python3 -I proxy.py
```

如果公网 IP 无法从 SSH 或本机路由识别，可以手动输入。HY2 的证书在本机生成。REALITY 仍需要能访问所选握手目标。Python、systemd、OpenSSL 和网络工具由操作系统提供。

## 构建与安全验证

基于 sing-box 1.14.13 的 [定制构建](ci/build-core.sh) 更新依赖并仅启用需要的特性。归档和对应源码按 SHA-256 固定。四个架构的模块清单随核心发布。离线源码包含 Go 的 vendor 目录、许可证和构建入口。安装好 Go 1.26.12 后运行 `bash ci/build-core.sh amd64 /path/to/offline-source.tar.gz`。省略第二个参数时，脚本从本仓库下载源码包。构建阶段关闭 Go 的外部模块下载。

## 文件与验证

- 配置位于 `/etc/shv-proxy/<协议>/`，核心位于 `/usr/local/lib/shv-proxy/<协议>/`，备份位于 `/var/backups/shv-proxy/<协议>/`。协议目录名为 snell、hy2、reality。备份含敏感信息，请妥善保管。
- 服务名为 `shv-snell.service`、`shv-hy2.service` 和 `shv-reality.service`。
- 下载的核心归档按 [资源清单](assets.lock.json) 校验 SHA-256。上游来源、对应源码和许可见 [第三方声明](THIRD_PARTY_NOTICES)。

在仓库根目录运行单元测试。单元测试模拟系统命令。CI 另在一次性 Ubuntu 24.04 主机运行真实服务测试，请勿在生产机执行 tests/systemd_smoke.py。VPS 的网络策略和公网连通性需在部署后单独验证。

```bash
python3 -m unittest discover -s tests -v
```

[集成测试](tests/integration.py) 使用实际 sing-box 进程验证本地代理流量与服务隔离。完整流程见 [GitHub Actions 工作流](.github/workflows/mirror-cores.yml)。
