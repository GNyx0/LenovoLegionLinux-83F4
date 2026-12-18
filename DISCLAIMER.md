# Disclaimer / 免责声明

This is an unofficial community project. It is **not affiliated with,
endorsed by or supported by Lenovo**, and it is not an official upstream
LenovoLegionLinux release. See [NOTICE.md](NOTICE.md) for attribution.

## Use at your own risk

The software writes to laptop firmware, EC and kernel interfaces, including
but not limited to:

- CPU power limits (RAPL PL1/PL2),
- fan curves and fan full-speed control,
- battery charge modes and device switches,
- the hybrid/discrete GPU mode request (applied on the next boot),
- a custom out-of-tree kernel module installed through DKMS.

Incorrect settings, unsupported hardware, firmware or kernel changes can cause
instability, overheating, unexpected fan behavior, loss of unsaved work, boot
problems, or hardware damage. **Back up your data and make sure you can
recover the machine (including firmware/BIOS access) before using it.**

This build has been tested only on a Lenovo Legion **Y9000P IAX10 (83F4)** with
BIOS **Q7CN37WW**, kernel **7.3.0-1007-oem**, and Ubuntu 26.04.1. Other
models, BIOS versions, kernels or distributions are unsupported and may
behave differently. Some operations require AC power; some changes take effect
only after a reboot.

**Secure Boot:** the DKMS kernel module must be signed with a key enrolled in
your firmware (MOK) or Secure Boot must allow it. This project does not supply
a signing key. Do not disable Secure Boot as a workaround if your machine has
BitLocker or other security requirements; configure MOK signing instead.

## CPU power sync and thermald

Enabling **CPU 功耗同步** uses `legiond` and disables/ stops the system
`thermald` service because both write the same RAPL limits. This is a
system-level policy change. You can disable it again from the same switch.
The EC/firmware still enforces thermal protection, but sustained CPU power
and temperature can increase.

## No warranty

The software is provided **“AS IS”, without warranty of any kind**, express or
implied, including but not limited to the warranties of merchantability,
fitness for a particular purpose and non-infringement. To the maximum extent
permitted by applicable law, the authors and contributors are not liable for
any direct, indirect, incidental, special, exemplary or consequential damages
arising from the use of this software. The full GPL warranty disclaimers in
`LICENSE` (upstream) and `LICENSE-GPL-3.0-or-later` (new UI/packaging) apply.

## Trademarks

Lenovo, Legion, Legion Zone and other product names are trademarks or
registered trademarks of their respective owners. Use of these names is for
identification and compatibility description only.
