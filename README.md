# Rkit

在 Linux VPS 上部署和管理 **Snell、Hysteria2、VLESS REALITY**。使用中文菜单，无需自有域名，安装后可直接查看 Mihomo 和 Loon 节点配置。

[最新版 v2.2.30](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/latest) · [Ubuntu 兼容性测试](https://github.com/LitchiCherry/Snell-hy2-vless-reality/actions/workflows/ubuntu-compatibility.yml)

## 一键运行

登录 VPS 后，以 root 执行。每次执行都会下载 GitHub 上当前最新版的脚本和校验值，校验通过后打开管理菜单。

```bash
url=https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/latest/download; curl -fsSL "$url/proxy.py" -o proxy.py && curl -fsSL "$url/SHA256SUMS" | grep -E '^[0-9a-f]{64}  proxy[.]py$' | sha256sum -c - && python3 -I proxy.py
```

以后输入 `rkit` 或 `Rkit` 即可打开菜单。也可在主菜单选择 **13 更新本脚本**，校验并安装最新版后会自动打开新版菜单。

本页对应版本的脚本摘要可用于单独核对。

```text
11374f61b5662e5f7fba62d28a2167295fb8dd951175201b8797739cc1f5fd26  proxy.py
```

## 运行环境

| 项目 | 要求 |
| --- | --- |
| Ubuntu Server | 已验证 24.04、24.10、25.04、25.10、26.04 和 26.10，测试架构为 amd64 |
| 系统工具 | systemd 247+、Python 3.8+、curl、iproute2 |
| 额外工具 | HY2 的自签名证书需要 OpenSSL。设置端口跳跃或限制访问来源需要 nftables |
| 可用核心架构 | amd64、arm64、386、armv7 |

Ubuntu 24.10、25.04 和 25.10 已结束官方维护。新部署可以选择 24.04 LTS、26.04 LTS 或 26.10。[Ubuntu 发布与维护周期](https://ubuntu.com/project/docs/release-team/list-of-releases/)

## 创建节点

在主菜单选择协议，再选 **1 安装**。脚本会尝试识别服务器公网 IP。首次配置成功后，节点立即启动并设为开机启动，菜单会显示客户端配置。

| 协议 | 入站 | 客户端与选项 |
| --- | --- | --- |
| Snell | TCP | 默认 V5，可用于 Mihomo 和 Loon。V6 可用于支持该版本的 Mihomo。V5 支持 UDP 转发，不支持 V5 QUIC 模式 |
| Hysteria2 | UDP | 使用 `www.bing.com` 作为自签名证书名，支持证书指纹、Salamander 和 UDP 端口跳跃 |
| VLESS REALITY | TCP | 使用 Vision，自动生成 UUID 和密钥，部署时选择握手目标 |

**端口放行由你管理。** 可在 **7 防火墙管理** 查看、添加和删除 UFW 规则。若 VPS 有云防火墙，还需在服务商控制台放行对应端口。HY2 启用跳跃时，云防火墙还需放行整个 UDP 跳跃范围。本机由 nftables 将跳跃流量转到主端口。修改主端口后，跳跃规则会随服务重启更新。

**访问来源默认允许所有 IP。** 限制来源时可填写 IP 或 CIDR，多个地址用英文逗号分隔。留空表示允许所有来源，节点仍需认证。

## 日常管理

| 主菜单 | 可以做什么 |
| --- | --- |
| 1–3 协议管理 | 安装、修改、启停、备份、恢复或删除对应节点。HY2 另有跳跃设置，Snell 可单独切换协议版本 |
| 4 查看节点配置 | 只列出可以查看的节点。选择后显示 Mihomo 和 Loon 配置，并退出菜单 |
| 5 BBR 加速管理 | 进入即显示状态，可开启或关闭 BBR，设置开机生效 |
| 6 删除已部署节点 | 选择要删除的 Rkit 节点，停止服务并取消开机启动 |
| 7 防火墙管理 | 查看 UFW 规则、本机监听和端口现状，添加或删除 UFW 放行 |
| 8 sing-box 核心管理 | 检查所有节点并统一更新，或清理旧核心缓存 |
| 9 IPv6 出口白名单 | 添加本地规则、导入或刷新远程规则文件 |
| 10 时区设置 | 查看当前时区，按需设为北京时间 |
| 11 检测回程路由 | 从 VPS 追踪到电信、联通、移动和教育网的八个目标 |
| 12 广告域名拦截 | 默认关闭，管理订阅和自动更新 |
| 13 更新本脚本 | 从 GitHub 下载并校验最新版，更新后自动打开新版菜单 |
| 14 卸载本脚本服务并删除所有节点 | 两次确认后删除 Rkit 快捷命令和托管节点，保留备份 |

主菜单状态栏显示协议、运行状态和监听端口。进入协议菜单可看到节点状态。Snell 版本和兼容说明在 Snell 菜单内查看。HY2 设置了端口跳跃时，跳跃范围显示在主端口旁边。

## 广告域名拦截

主菜单 **12 广告域名拦截** 默认关闭。开启后由 Rkit 管理的 Snell、HY2 和 VLESS REALITY 共用订阅。内置 Peter Lowe 精简名单，也可添加 HTTPS 域名列表、Hosts 或 Clash 域名规则文件。只处理经节点转发的连接。目标只提供 IP 时会尝试从 HTTP、TLS 或 QUIC 读取可见域名，匹配才拦截。没有可见域名时按已有策略转发。

自动更新默认每 24 小时，可设置为 1 至 168 小时，定时器每小时检查。下载或配置验证失败时保留上一份规则。应用有变化的规则时，会依次重启需要重新加载配置的运行中节点，并显示每个节点的重启和检查进度。

在广告域名拦截菜单选择 **7 开启或关闭记录** 后，可用 **6 查看拦截记录** 汇总过去一小时的广告拒绝。相同域名和协议合并计数，最近命中排在前面。每页 50 条，回车看下一页，输入 0 返回上一级。记录默认关闭，新增的记录只包含被广告规则拒绝的域名和识别方式。

## IPv6 出口白名单

在主菜单选择 **9 IPv6 出口白名单**。这项设置只作用于 Rkit 节点转发的流量。默认用 IPv4 连接目标。白名单域名只解析 IPv6，白名单里的 IPv6 地址和网段也走 IPv6。客户端如果只传了一个 IPv4 地址，域名规则无法命中。节点会拒绝未列入白名单的 IPv6 地址。

例如选择 **2 添加本地规则**，输入 `DOMAIN,gspe1-ssl.ls.apple.com`。应用前检查当前网卡、IPv6 路由与源地址。应用会校验所有 Rkit 节点的配置并重启有改动的服务；失败时恢复原配置。清单和生成后的节点配置都保存在本机。更新管理脚本后，已有节点会在首次保存白名单时应用该出口策略。

选择 **1 查看白名单**，可分组查看本地规则和各远程文件已导入的域名、IPv6 地址与网段。

远程文件使用 HTTPS 直链，可选 Clash `classical`、`domain`、`ipcidr` 的文本或 `payload:` 列表格式。支持 `DOMAIN`、`DOMAIN-SUFFIX`、`DOMAIN-KEYWORD`、`DOMAIN-REGEX` 和 IPv6 CIDR。规则里的策略名只作为 Clash 兼容字段。菜单 **4 刷新远程规则** 会重新下载，失败时保留上次应用的规则。

可用 `sudo Rkit --test-ipv6-egress` 测试公网 Apple GCC 和未列入白名单的 IPv4 请求。测试使用临时本地代理。

## 时区与网络检测

在 **10 时区设置** 可设置 `Asia/Shanghai`，并查看生效时区和当前本地时间。**11 检测回程路由** 需要系统安装 `traceroute` 或 `tracepath`。

诊断代码随 Rkit 分发。原版回程工具、引用文件和后续更新的对比依据见 [资源审查](docs/RESOURCE_AUDIT.md)。

## 下载与维护

三个协议都使用 sing-box **1.14.13-rkit.1**，各自使用独立的配置和 systemd 服务。更新管理脚本后，已有节点继续使用原核心。需要切换时，在主菜单选 **8 sing-box 核心管理 → 1 更新 sing-box 核心**。脚本逐个检查节点配置，全部通过后才更新。

逐个测试节点并确认新核心可用后，可选 **8 sing-box 核心管理 → 2 清理旧核心**。两次输入 `y` 才会删除列出的旧核心下载包。

- [管理脚本、离线管理包和校验值](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/latest)
- [四种架构的 sing-box 核心和离线源码](https://github.com/LitchiCherry/Snell-hy2-vless-reality/releases/tag/sing-box-1.14.13-rkit.1)
- [下载校验清单](assets.lock.json) · [构建方法与许可](THIRD_PARTY_NOTICES)

离线运行时，将所需架构的核心归档放在同一目录，用 `SHV_ASSET_DIR=/path/to/assets RKIT_NO_IP_LOOKUP=1 python3 -I proxy.py` 启动。项目 Releases 保留最新管理脚本及安装和回滚仍需的核心文件。

## 参考项目

| 项目 | 参考内容 |
| --- | --- |
| [yaog6700-bit/snell-v6](https://github.com/yaog6700-bit/snell-v6) | Snell 安装流程与 20 位随机 PSK |
| [sing-box-yg](https://github.com/yonggekkk/sing-box-yg)、[Hysteria-yg](https://github.com/yonggekkk/Hysteria-yg) | HY2 无自有域名部署与 UDP 跳跃 |
| [v2ray-agent（vasma）](https://github.com/mack-a/v2ray-agent)、[Linux-NetSpeed](https://github.com/ylx2016/Linux-NetSpeed) | REALITY 参数与 BBR + FQ 设置 |
| [sing-box](https://github.com/SagerNet/sing-box)、[Mihomo 文档](https://wiki.metacubex.one/config/proxies/)、[Loon 文档](https://nsloon.app/docs/Node/) | 服务端实现与客户端配置 |

安装文件由本仓库提供。
