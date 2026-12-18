# Debian packages

`build-debs.sh` builds the three Release packages without requiring root:

| Package | Architecture | Contents |
|---|---|---|
| `legion-control` | `all` | PyQt6 UI, `/usr/bin/legion-control` (and `legion-gui-83f4` alias), desktop entry, icon, docs |
| `legiond-83f4` | `amd64` | Newer `legiond`/`legiond-ctl` (with `cpu_powerlimit_sync`), systemd `legiond.service`, `/etc/legion_linux/legiond.ini` |
| `lenovolegionlinux-83f4-dkms` | `amd64` | DKMS source for `legion-laptop` with the `model_q7cn_83f4` configuration, DKMS registration scripts |

The packages are **not** installed by the build script and are not GPG-signed.

## Build

Prerequisites (Ubuntu/Debian):

```bash
sudo apt install build-essential dkms libinih-dev python3 python3-pyqt6
bash packaging/build-debs.sh
```

Output is written to `dist/`, together with `SHA256SUMS`. The build script
rebuilds the daemon binaries from `extra/service/legiond`, copies the UI
Python sources, and stages the DKMS source. It does not touch the running
system's kernel modules or systemd services.

## Package relationships

- `legion-control` Depends on `python3-pyqt6`, `python3`, `dmidecode`,
  `pciutils`; it Recommends `pkexec`, `xauth`, `legiond-83f4`,
  `lenovolegionlinux-83f4-dkms`.
- `legiond-83f4` Depends on `lenovolegionlinux-83f4-dkms` and Conflicts
  with/Replaces the distribution package `legiond`. The distribution
  `legiond` 0.0.20 does not have `cpu_powerlimit_sync`, so the UI detects
  this and keeps the switch disabled rather than pretending it works.
- `lenovolegionlinux-83f4-dkms` Conflicts with/Replaces
  `lenovolegionlinux-dkms`, because both build a module named
  `legion-laptop`.

These conflicts can cause apt to remove existing LenovoLegionLinux packages.
Read the package descriptions and `DISCLAIMER.md` before installing.

## Secure Boot and kernel headers

The DKMS package registers the module with DKMS and runs
`dkms add/build/install` for the currently running kernel from its `postinst`.
It does not force a failure if the build cannot complete (for example,
missing headers); the postinst prints recovery commands instead. In that
case:

```bash
sudo apt install build-essential linux-headers-$(uname -r)
sudo dkms autoinstall
sudo reboot
```

With Secure Boot enabled, sign the module with a key enrolled in the
machine's MOK database (or use your distribution's Secure Boot signing
machinery). This project ships no signing key. `dkms` and the kernel may
require additional MOK configuration; see the upstream LenovoLegionLinux
installation guide. Do not disable Secure Boot/BitLocker just to load the
module if your security requirements say otherwise.

The module is tested on Y9000P IAX10 (83F4) with BIOS Q7CN37WW and kernel
7.3.0-1007-oem. Other models/kernels are not validated by this project.

## Install from the downloaded `.deb` files

```bash
sudo apt install \
  ./lenovolegionlinux-83f4-dkms_1.0.0-1_amd64.deb \
  ./legiond-83f4_1.0.0-1_amd64.deb \
  ./legion-control_1.0.0-1_all.deb
sudo reboot
```

Launch from the application menu (**Legion Control (83F4)**, via `pkexec`) or
`sudo legion-control`.

## Signing

The repository README and `NOTICE.md` describe the licenses:
upstream LenovoLegionLinux is GPL-2.0 (some files GPL-2.0-or-later); the new
UI and packaging are GPL-3.0-or-later. `.deb` files in the GitHub release are
unsigned. Verify `SHA256SUMS` before installing.
