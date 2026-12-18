# Legion Control v1.0.1

Follow-up release for the **Y9000P IAX10 (83F4)** custom LenovoLegionLinux
build. It fixes the maximized/full-screen layout regression reported after
v1.0.0.

## Changes

- **Responsive dashboard**
  - Cap the CPU/GPU/DRAM gauges and page content width so they no longer
    stretch to 1000 px in a maximized window.
  - A 1360×860 window keeps the compact dashboard.
  - On tall windows the dashboard shows four additional trend charts
    (fan RPM, CPU/GPU power, usage and frequency) instead of empty space or
    oversized gauges.
  - The same responsive content-width limit is applied to all pages.
- **Frameless window resizing**
  - Visible bottom-right resize grip, correct positioning on first show.
  - All window edges/corners use system resize; scrollbar drags are not
    intercepted.
- **History**
  - CPU/GPU frequency is now kept in the 60-second history for charts.

## Packages

The v1.0.1 assets use the same structure as v1.0.0:

- `legion-control_1.0.1-1_all.deb`
- `legiond-83f4_1.0.1-1_amd64.deb` (daemon code unchanged; version bump)
- `lenovolegionlinux-83f4-dkms_1.0.1-1_amd64.deb` (module code unchanged;
  version bump)
- `SHA256SUMS`

## Install

```bash
sudo apt install \
  ./lenovolegionlinux-83f4-dkms_1.0.1-1_amd64.deb \
  ./legiond-83f4_1.0.1-1_amd64.deb \
  ./legion-control_1.0.1-1_all.deb
sudo reboot
```

Launch from the app menu **Legion Control (83F4)** or run `sudo legion-control`.

## Notes

- Tested on Y9000P IAX10 (83F4), BIOS Q7CN37WW, Ubuntu 26.04.1, kernel
  7.3.0-1007-oem.
- Secure Boot users must sign the DKMS module with a MOK-enrolled key;
  kernel headers and DKMS build tools are required.
- Packages are unsigned; verify `SHA256SUMS`.
- License: new UI/packaging GPL-3.0-or-later; upstream LenovoLegionLinux
  GPL-2.0 / GPL-2.0-or-later. See `LICENSE`, `LICENSE-GPL-3.0-or-later`,
  `NOTICE.md` and `DISCLAIMER.md`.
- Unofficial community release; not affiliated with or endorsed by Lenovo
  or the upstream LenovoLegionLinux project.
