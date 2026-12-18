# Legion Control — Y9000P IAX10（83F4）定制版 LenovoLegionLinux

这是一个**独立的社区项目**，面向 **联想拯救者 Y9000P IAX10（83F4，BIOS Q7CN37WW）**：
包含针对 83F4 的 LenovoLegionLinux 内核模块型号配置，以及一个全新的现代化
PyQt6 控制中心 **Legion Control**。本项目不是 LenovoLegionLinux 官方仓库，
也不是它的官方衍生发布。

最新版本：**v1.0.1** · [下载 .deb 与 SHA256SUMS](https://github.com/GNyx0/LenovoLegionLinux-83F4/releases/latest)

> **非官方项目**：与 Lenovo 及 LenovoLegionLinux 上游无隶属或背书关系。
> “Lenovo / Legion / Legion Zone” 是 Lenovo 的商标。详见
> [NOTICE.md](NOTICE.md) 与 [DISCLAIMER.md](DISCLAIMER.md)。
> 请先阅读免责声明：本项目会写入固件/EC/内核接口，使用风险自负。

![Legion Control 首页](docs/83f4/screenshots/dashboard.png)
![最大化窗口的响应式布局](docs/83f4/screenshots/dashboard-maximized.png)

## 支持范围

- 已验证：Y9000P IAX10（DMI `83F4`，`Q7CN37WW`），Ubuntu 26.04.1，内核
  `7.3.0-1007-oem`，python3-pyqt6。
- 驱动包含上游 LenovoLegionLinux 对其它机型的支持，但本项目只对 83F4
  做了实机验证；其它机型请自行确认，风险自负。
- 需要 x86-64；内核模块通过 DKMS 构建。Secure Boot 用户需要自行配置 MOK
  签名（不要为了使用本模块而随意关闭 Secure Boot/BitLocker）。

## 从 Releases 安装

下载 Release 中的三个 `.deb` 后：

```bash
sudo apt install \
  ./lenovolegionlinux-83f4-dkms_1.0.1-1_amd64.deb \
  ./legiond-83f4_1.0.1-1_amd64.deb \
  ./legion-control_1.0.1-1_all.deb
sudo reboot
```

说明：

- `lenovolegionlinux-83f4-dkms` 安装定制内核模块（`legion-laptop`）。它与
  发行版包 `lenovolegionlinux-dkms` 冲突并替换它；需要当前内核的 headers
  以及 DKMS 构建环境。Secure Boot 开启时，模块需用已登记到固件的 MOK 签名。
- `legiond-83f4` 是带 `cpu_powerlimit_sync` 的新版上游 daemon，与发行版
  旧版 `legiond` 冲突并替换它。安装后**不会**自动启用服务。
- `legion-control` 是界面本体。启动方式：
  - 应用菜单里的 **Legion Control (83F4)**（使用 `pkexec` 提权）；
  - 或在终端执行 `sudo legion-control`。
  - 入口脚本也会生成兼容命令 `legion-gui-83f4`。

安装后若构建内核模块失败，请检查 DKMS 输出：

```bash
sudo dkms status
sudo dkms autoinstall
# 需要时，按当前内核安装 headers：
sudo apt install build-essential linux-headers-$(uname -r)
```

## 功能

- **性能**：安静 / 均衡 / 野兽 / 超能 / 自定义 五档（`platform_profile`）；
  自定义模式可调 CPU PL1/PL2、交叉负载功耗、CPU/GPU 温度墙、GPU 交流功耗
  偏移；支持保存调校预设。
- **CPU 功耗同步**：`legiond` 按模式把固件的 PL1/PL2 默认值写入 CPU RAPL。
  开关会停用/恢复 `thermald`（两者会争用同一组 RAPL 寄存器）。
- **风扇**：10 点等级曲线编辑器、内置预设、用户预设保存/载入/删除、
  三风扇 RPM 曲线、风扇全速、进入自定义模式时自动应用保存的曲线（默认关闭）。
- **电池**：常规 / 快充 / 养护、健康度与循环次数、AC/USB-PD 通电自启、开盖自启。
- **设备**：Fn 锁、Windows 键、触控板、关机 USB 充电、白色键盘背光亮度。
  摄像头是本机物理 e-Shutter，软件无法切换。
- **显示**：面板/GPU/显存信息、混合模式（G-Sync）启动请求、OLED 保护
  （GNOME 深色外观/夜间模式/自动隐藏 Dock）。
- **监控**：CPU/GPU 温度、占用、功耗、频率与三风扇滚动曲线；按采样间隔开始
  记录并导出 CSV。
- **系统**：处理器、BIOS/EC、LLL 模块签名、DKMS；SMBIOS 内存条、NVMe、
  网卡、音频、面板详情；界面状态与采样间隔；重启到固件设置。
- **其他**：托盘菜单与后台通知、窗口边缘/右下角拖动调整大小、记住上次页面
  与窗口几何。
- **响应式布局**：窗口可以自由拖动边缘/角落调整大小。仪表尺寸和页面内容宽度
  有上限；窗口足够高时，首页会追加风扇/功耗/占用/频率趋势图，而不是把三个
  仪表拉伸成整屏大小。1360×860 下保持紧凑布局。

![性能页](docs/83f4/screenshots/performance.png)
![风扇页](docs/83f4/screenshots/fan.png)

界面图标和图形由应用自己的 QPainter 代码绘制；没有使用 Lenovo 安装包中的
图片、字体、图标或其它专有资源。Legion Zone 安装包仅用于功能对照分析，
未随项目分发。

## 不包含的内容

Legion Zone 的 Windows 专属能力：游戏中心、加速器/XunYou、AI 助手/变声、
高光录制、外设管理、系统清理/DLL 修复、账号/商店/更新等。这些依赖 Windows
服务、内核驱动或云端。RGB 灯效、刷新率/色域/HDR 切换、独显直连完整 MUX
切换、CPU/GPU 超频在本分支也未实现；CPU OC 在本机固件为
`issupportcpuoc=0`，GPU OC 需要 NVIDIA 用户态接口且不属于上游 LLL。

## 从源码构建 .deb

需要 `dpkg-deb`、`gcc`、`make`、`libinih-dev`、Python 3 + PyQt6（生成图标）。

```bash
git clone https://github.com/GNyx0/LenovoLegionLinux-83F4.git
cd LenovoLegionLinux-83F4
git checkout 83f4-custom
bash packaging/build-debs.sh
ls -l dist/
```

构建脚本在 `dist/` 生成三个 `.deb` 和 `SHA256SUMS`。它不会自动安装或修改
当前系统的包；是否安装由你决定。

## 验证与已知限制

- 硬件写入/恢复测试（详见 [docs/83f4/verify_controls.py](docs/83f4/verify_controls.py) 与提交历史）：
  性能模式、PL1/CPU 温度墙、风扇曲线、风扇全速、充电模式、Fn/Windows 键/
  触控板/AC 与 USB-C 自启/开盖自启、键盘背光、OLED 三个 GNOME 开关通过。
- 摄像头 `camera_power` 不可软件切换，已从界面移除。
- CPU 功耗同步实测：performance 130/190 W、balanced 90/125 W；custom 由
  固件处理。
- 混合模式只完成了同值写入验证，真实切换后重启的显示路由未在实机验证。
- 重启后的自动加载尚未完成整体验证；这是后续验证项。
- 默认保持 `thermald` 运行、CPU 功耗同步关闭；启用前请阅读界面确认提示。

## 许可证与上游

- 上游 LenovoLegionLinux（johnfanv2 及贡献者）：
  https://github.com/johnfanv2/LenovoLegionLinux ，许可证见根目录
  [LICENSE](LICENSE)（GPL-2.0；部分文件为 GPL-2.0-or-later）。
- 本分支新增的 **Legion Control UI 与打包脚本**：GPL-3.0-or-later，见
  [LICENSE-GPL-3.0-or-later](LICENSE-GPL-3.0-or-later) 以及源代码中的
  SPDX 头。
- 83F4 内核模块配置等衍生修改：GPL-2.0-or-later（与上游文件头一致）。
- 选用 GPL-3.0-or-later 的原因是新 UI 使用 GPLv3 的 PyQt6；上游 GPL-2.0
  组件沿用原许可证，不作为单一作品重新许可。
- 详见 [NOTICE.md](NOTICE.md)。
