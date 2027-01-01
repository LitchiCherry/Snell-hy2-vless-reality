# 资源审查

## VPS 使用的文件

| 用途 | 来源和检查 |
| --- | --- |
| Rkit 管理器和诊断菜单 | 本仓库的 `proxy.py`。发布包提供 SHA-256，README 的一键命令校验后运行 |
| sing-box 核心 | 本仓库的 Releases。四架构归档、原始源码和离线构建源码记录在 `assets.lock.json`。下载后验证归档 SHA-256，执行前验证核心版本和源码修订 |
| 旧核心和回滚 | 本仓库保留上一核心 Release。管理脚本也锁定了该版本的四架构归档 |
| 系统命令 | 由操作系统提供，例如 `timedatectl`、`traceroute` 或 `tracepath`、`curl`、`nft` 和 OpenSSL。菜单不自动安装系统软件 |
| 用户选择的远程 Clash 清单 | 只解析为目标规则数据。下载限定 HTTPS 和公网 IPv4，不跟随跳转；失败保留已应用的清单 |
| 网络检测目标 | Apple、YouTube、Netflix、Disney+、ChatGPT、IP 查询服务和回程目标需要实时访问。诊断读取 HTTPS 响应或探测结果，不执行响应内容 |

CI 的 Ubuntu 镜像、系统包和固定版本 GitHub Actions 属于测试环境的依赖。参考项目链接和上游地址供人工维护和对比。

## 回程与解锁工具

审查时把短链接解析到实际入口，保存固定提交下的脚本和引用资源的 SHA-256。详情见 [上游资源清单](upstream-diagnostics.json)。审查样本仅用于静态检查。

| 原版入口 | 审查发现 | Rkit 实现 |
| --- | --- | --- |
| `git.io/autobesttrace` | 直接下载并执行 `besttrace2021` 或 `besttrace32`。未取得对应可重建源码和再分发依据。仓库中的默认 64 位程序仅适用于 x86-64 | 沿用八个回程检测目标。使用发行版提供的 traceroute 或 tracepath，显示各跳的地址和延迟 |
| `check.unlock.media -M 4` | 入口下载 Cookie、两份地区代码数据、五份广告脚本和两种架构的 Instagram Music ELF 程序。广告脚本样本仅输出文本和链接，原调用会执行下次下载的内容。原入口还包含第三方会话 Cookie、运行计数请求和系统依赖安装分支 | 内置 IPv4 公开页面检查。显示 Apple GCC、YouTube Premium 地区提示和 Netflix 样本页面等结果。未覆盖原脚本的所有服务、账户登录和播放授权 |

原版可执行文件、Cookie 和广告脚本不作为部署资源。没有取得源码的二进制无法完成代码级审查；记录其已读取文件的摘要，用于以后对比变化。

## 后续更新

先从 [上游资源清单](upstream-diagnostics.json) 中的原始地址检查提交，再下载固定修订。对照每项的 SHA-256，检查新增 URL、下载、执行和系统修改路径。只有经审查、许可允许且实际需要分发的文件才加入本仓库。Rkit 的安装链接和可下载核心始终指向项目 Releases。
