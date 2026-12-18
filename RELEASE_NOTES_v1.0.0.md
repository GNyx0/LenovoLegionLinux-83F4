# Legion Control v1.0.0

Initial public release of the community **Y9000P IAX10 (83F4)** build of
LenovoLegionLinux with the new **Legion Control** PyQt6 control center.

## Assets

- `legion-control_1.0.0-1_all.deb` — modern UI, desktop entry, icon, docs.
- `legiond-83f4_1.0.0-1_amd64.deb` — newer upstream daemon with
  `cpu_powerlimit_sync`, systemd unit and config; conflicts with the
  distribution `legiond` package.
- `lenovolegionlinux-83f4-dkms_1.0.0-1_amd64.deb` — DKMS kernel module with
  the dedicated `model_q7cn_83f4` configuration; conflicts with/replaces
  `lenovolegionlinux-dkms`.
- `SHA256SUMS` — SHA-256 checksums for the three `.deb` files.

## Install

```bash
sudo apt install \
  ./lenovolegionlinux-83f4-dkms_1.0.0-1_amd64.deb \
  ./legiond-83f4_1.0.0-1_amd64.deb \
  ./legion-control_1.0.0-1_all.deb
sudo reboot
```

Then launch **Legion Control (83F4)** from the app menu, or run
`sudo legion-control`. Secure Boot users must sign the DKMS module with a
MOK-enrolled key; kernel headers for the running kernel and DKMS build tools
are required. See [README_83F4.md](README_83F4.md) and
[packaging/README.md](packaging/README.md) for details.

## Highlights

- Performance modes, custom CPU/GPU power/temperature tuning, CPU RAPL
  power-limit sync via legiond (opt-in; disables thermald while active).
- Fan curve editor, built-in and user presets, fan full speed, optional
  auto-apply on entering custom mode.
- Battery charge modes, instant boot / USB-C boot, device switches, white
  keyboard backlight.
- Monitoring with CSV recording/export; extended hardware details; OLED
  GNOME helpers; hybrid-mode request; tray icon; UI state persistence.
- Frameless window can be resized from the edges and the visible
  bottom-right grip.

## Known limitations

- Tested only on Y9000P IAX10 (83F4), BIOS Q7CN37WW, Ubuntu 26.04.1,
  kernel 7.3.0-1007-oem, with python3-pyqt6.
- Camera privacy is a physical e-Shutter and cannot be toggled in software.
- Hybrid/discrete GPU mode request is written for the next boot; actual
  display routing after a real switch has not been validated.
- Reboot auto-load of the custom module is still being validated.
- CPU/GPU overclock, RGB effects, Windows-only Legion Zone services and
  Windows display/color controls are not included.
- Packages are unsigned. Verify `SHA256SUMS`; review the scripts before use.

## License and attribution

Upstream LenovoLegionLinux (johnfanv2 and contributors) is GPL-2.0 (some
files GPL-2.0-or-later). The new Legion Control UI and packaging are
GPL-3.0-or-later. See [LICENSE](LICENSE),
[LICENSE-GPL-3.0-or-later](LICENSE-GPL-3.0-or-later), [NOTICE.md](NOTICE.md)
and [DISCLAIMER.md](DISCLAIMER.md).

This release is unofficial and not affiliated with or endorsed by Lenovo or
the upstream LenovoLegionLinux project. No Lenovo proprietary assets are
included.
