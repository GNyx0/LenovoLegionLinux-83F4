# NOTICE / Attribution

This repository is a **community fork** derived from
[LenovoLegionLinux](https://github.com/johnfanv2/LenovoLegionLinux) by
johnfanv2 and contributors, with a dedicated configuration for the
**Lenovo Legion Y9000P IAX10 (83F4, BIOS Q7CN37WW)** and a new control-center
application called **Legion Control**.

## Upstream project

- **Upstream:** LenovoLegionLinux — https://github.com/johnfanv2/LenovoLegionLinux
- **Upstream license:** GNU General Public License v2; see the repository's
  `LICENSE`. Individual upstream files that carry an
  `SPDX-License-Identifier: GPL-2.0-or-later` header (for example
  `kernel_module/legion-laptop.c`) are licensed under those terms.
- **Base:** this custom branch is based on upstream commit `031ba66` and adds
  the custom model configuration `model_q7cn_83f4`, the new UI, packaging and
  related changes.
- Upstream code, docs and build scripts remain the work of upstream authors
  and retain their original copyright and license notices.

## Custom work in this fork

- **83F4 driver configuration** (`model_q7cn_83f4`, DMI matching, fan-curve
  model flag): derivative of the upstream kernel module; distributed under
  GPL-2.0-or-later, consistent with the SPDX header in
  `kernel_module/legion-laptop.c`.
- **Legion Control** (`python/legion_linux/legion_linux/legion_control/` and
  `legion_control_app.py`) and its packaging scripts: Copyright (C) 2026
  GNyx0, licensed under **GPL-3.0-or-later**. See
  `LICENSE-GPL-3.0-or-later` and the SPDX headers in those files.
- This GPL-3.0-or-later licensing is chosen because the UI uses **PyQt6**
  (Riverbank Computing), which is distributed under the GPL v3; basing the
  new UI on GPL-2.0-or-later would make downstream distribution less
  straightforward. The upstream GPL-2.0 components are kept as separate
  works/aggregate components and are not relicensed.

## Third-party components

- **PyQt6 / Qt 6** — Riverbank Computing / The Qt Company; GPL v3. The Python
  UI depends on the system package `python3-pyqt6` and does not bundle Qt.
- **Python**, **systemd**, **DKMS**, **librt/glibc**, **libinih** and other
  system libraries are used as runtime dependencies under their own licenses.
- The `legiond-83f4` package contains binaries built from the upstream
  LenovoLegionLinux daemon source; their upstream license/copyright notices
  apply. The package's copyright file records the details.

## Lenovo and Legion Zone

This project is **not affiliated with, endorsed by, or supported by Lenovo**.
"Lenovo", "Legion" and "Legion Zone" are trademarks of Lenovo.

The official **Legion Zone** installer (`LZSetup.exe`, provided by the user)
was unpacked **only to study its feature set for interoperability**. No
Lenovo code, binaries, images, fonts, icons or other proprietary assets from
that installer are included in this repository or its packages. All Legion
Control icons and graphics are drawn by its own source code. Features that
are Windows-only or depend on Lenovo proprietary services are not included.
