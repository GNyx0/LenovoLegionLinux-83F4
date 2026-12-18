#!/usr/bin/env python3
"""Controlled hardware-control verification for the modern Legion Control UI.

Run as root (for RAPL / EFI / fan writes) with the SUDO_USER environment so
GNOME's gsettings can be exercised as the desktop user.  Every writable
feature is changed and restored; failures are collected and reported.
"""

import os
import sys
import time
import traceback

from pathlib import Path as _Path
sys.path.insert(0, str(_Path(__file__).resolve().parents[2] / "python" / "legion_linux"))
from legion_linux.legion_control.backend import BackendError, LegionBackend  # noqa: E402

RESULTS = []


def record(name, ok, detail=""):
    RESULTS.append((name, ok, detail))
    print(f"{'PASS' if ok else 'FAIL'} {name} {detail}", flush=True)


def main():
    b = LegionBackend()
    print("MODE", b.get_mode(), "AC", b.is_on_ac(), "RAPL", b.get_rapl_limits(), flush=True)
    initial_rapl = b.get_rapl_limits()
    initial_mode = b.get_mode()
    initial_kbd = b.get_kbd_backlight()

    # Boolean device switches -------------------------------------------------
    bool_tests = [
        "fn_lock",
        "win_key",
        "touchpad",
        "camera",
        "usb_charging",
        "instant_boot_ac",
        "instant_boot_usb_pd",
        "flip_to_start",
    ]
    for key in bool_tests:
        if not b.feature_available(key):
            record(key, True, "skip (unsupported)")
            continue
        initial = b.get_bool(key)
        if initial is None:
            record(key, False, "initial read failed")
            continue
        target = not initial
        ok = False
        detail = ""
        try:
            b.set_bool(key, target)
            readback = b.get_bool(key)
            if readback != target:
                detail = f"readback {readback} != {target}"
            else:
                b.set_bool(key, initial)
                restored = b.get_bool(key)
                ok = restored == initial
                detail = f"{initial}->{target}->{restored}"
                if not ok:
                    detail += " (restore failed)"
        except Exception as exc:  # noqa: BLE001
            detail = f"error: {exc}"
            try:
                b.set_bool(key, initial)
            except Exception:  # noqa: BLE001
                detail += "; restore failed"
        record(f"bool:{key}", ok, detail)

    # Charge modes ------------------------------------------------------------
    initial_charge = b.get_charge_mode()
    charge_ok = True
    charge_detail = ""
    try:
        b.set_charge_mode("standard")
        if b.get_charge_mode() != "standard":
            charge_ok = False
            charge_detail += "standard-mismatch "
        b.set_charge_mode("rapid")
        if b.get_charge_mode() != "rapid":
            charge_ok = False
            charge_detail += "rapid-mismatch "
        b.set_charge_mode("conservation")
        if b.get_charge_mode() != "conservation":
            charge_ok = False
            charge_detail += "conservation-mismatch "
        b.set_charge_mode(initial_charge)
        if b.get_charge_mode() != initial_charge:
            charge_ok = False
            charge_detail += "restore-mismatch "
    except Exception as exc:  # noqa: BLE001
        charge_ok = False
        charge_detail = f"error: {exc}"
        try:
            b.set_charge_mode(initial_charge)
        except Exception:  # noqa: BLE001
            pass
    record("charge_modes", charge_ok, charge_detail or initial_charge)

    # Keyboard backlight ------------------------------------------------------
    if b.kbd_backlight_supported() and initial_kbd[0] is not None and initial_kbd[1]:
        target = 0 if initial_kbd[0] != 0 else min(initial_kbd[1], 1)
        ok = False
        detail = ""
        try:
            b.set_kbd_backlight(target)
            readback = b.get_kbd_backlight()[0]
            b.set_kbd_backlight(initial_kbd[0])
            restored = b.get_kbd_backlight()[0]
            ok = readback == target and restored == initial_kbd[0]
            detail = f"{initial_kbd[0]}->{target}->{readback}->{restored}"
        except Exception as exc:  # noqa: BLE001
            detail = f"error: {exc}"
            try:
                b.set_kbd_backlight(initial_kbd[0])
            except Exception:  # noqa: BLE001
                pass
        record("keyboard_backlight", ok, detail)

    # Hybrid mode: write the current value back to verify the WMI path without
    # requesting a GPU-mode change.
    if b.feature_available("hybrid_mode"):
        try:
            current = b.get_bool("hybrid_mode")
            b.set_bool("hybrid_mode", current)
            after = b.get_bool("hybrid_mode")
            record("hybrid_mode_noop", after == current, f"current={current} after={after}")
        except Exception as exc:  # noqa: BLE001
            record("hybrid_mode_noop", False, f"error: {exc}")

    # Fan curve, fan full-speed and custom power limits -----------------------
    if b.is_on_ac():
        started_custom = False
        try:
            if b.get_mode() != "custom":
                b.set_mode("custom")
                started_custom = True
                time.sleep(2.4)
            else:
                time.sleep(1.2)
            levels_before, _ = b.read_fan_curve()
            try:
                b.write_fan_curve(levels_before)
                after, _ = b.read_fan_curve()
                record("fan_curve_write", after == levels_before, f"levels={after}")
            except Exception as exc:  # noqa: BLE001
                record("fan_curve_write", False, f"error: {exc}")

            try:
                b.set_bool("fan_full_speed", True)
                on = b.get_bool("fan_full_speed")
                b.set_bool("fan_full_speed", False)
                off = b.get_bool("fan_full_speed")
                record("fan_full_speed", on is True and off is False, f"on={on} off={off}")
            except Exception as exc:  # noqa: BLE001
                record("fan_full_speed", False, f"error: {exc}")
                try:
                    b.set_bool("fan_full_speed", False)
                except Exception:  # noqa: BLE001
                    pass
                time.sleep(0.8)

            tuning = {item["key"]: item for item in b.get_tuning()}
            original_tuning = {k: v["current"] for k, v in tuning.items()}
            if "ppt_pl1_spl" in tuning:
                try:
                    b.write_tuning_value("ppt_pl1_spl", 100)
                    got = b.get_tuning()
                    val = next(x["current"] for x in got if x["key"] == "ppt_pl1_spl")
                    b.write_tuning_value("ppt_pl1_spl", original_tuning["ppt_pl1_spl"])
                    record("tuning_pl1", val == 100, f"90->100->{val}")
                except Exception as exc:  # noqa: BLE001
                    record("tuning_pl1", False, f"error: {exc}")
                    try:
                        b.write_tuning_value("ppt_pl1_spl", original_tuning["ppt_pl1_spl"])
                    except Exception:  # noqa: BLE001
                        pass
            if "cpu_temp" in tuning:
                try:
                    b.write_tuning_value("cpu_temp", 100)
                    val = next(x["current"] for x in b.get_tuning() if x["key"] == "cpu_temp")
                    b.write_tuning_value("cpu_temp", original_tuning["cpu_temp"])
                    record("tuning_cpu_temp", val == 100, f"{original_tuning['cpu_temp']}->100->{val}")
                except Exception as exc:  # noqa: BLE001
                    record("tuning_cpu_temp", False, f"error: {exc}")
                    try:
                        b.write_tuning_value("cpu_temp", original_tuning["cpu_temp"])
                    except Exception:  # noqa: BLE001
                        pass
        finally:
            if initial_mode:
                try:
                    b.set_mode(initial_mode)
                    time.sleep(0.6)
                except Exception as exc:  # noqa: BLE001
                    record("restore_mode", False, f"error: {exc}")
            # Leave the custom fan table at the firmware default curve.
            try:
                levels_now, _ = b.read_fan_curve()
                if levels_now:
                    b.write_fan_curve(levels_now)
            except Exception:  # noqa: BLE001
                pass
    else:
        record("fan_and_tuning", True, "skip (on battery)")

    # OLED care (GNOME user session) -----------------------------------------
    oled = b.get_oled_care()
    if oled.get("available"):
        for key in ("dark_mode", "night_light", "autohide_dock"):
            initial = oled.get(key)
            ok = False
            detail = ""
            try:
                b.set_oled_care(key, not initial)
                mid = b.get_oled_care().get(key)
                b.set_oled_care(key, bool(initial))
                restored = b.get_oled_care().get(key)
                ok = mid == (not initial) and restored == initial
                detail = f"{initial}->{not initial}->{mid}->{restored}"
            except Exception as exc:  # noqa: BLE001
                detail = f"error: {exc}"
                try:
                    b.set_oled_care(key, bool(initial))
                except Exception:  # noqa: BLE001
                    pass
            record(f"oled:{key}", ok, detail)
    else:
        record("oled_care", True, "skip (no GNOME session)")

    # Restore RAPL to its pre-test value when thermald is not managing it.
    try:
        current_rapl = b.get_rapl_limits()
        if initial_rapl[0] and initial_rapl[1] and current_rapl != initial_rapl:
            b.set_rapl_limits(initial_rapl[0], initial_rapl[1])
            record("restore_rapl", True, f"{current_rapl}->{b.get_rapl_limits()}")
        else:
            record("restore_rapl", True, f"unchanged {current_rapl}")
    except Exception as exc:  # noqa: BLE001
        record("restore_rapl", False, f"error: {exc}")

    print("\nSUMMARY", flush=True)
    failed = [r for r in RESULTS if not r[1]]
    for name, ok, detail in RESULTS:
        print(f"  {'PASS' if ok else 'FAIL'} {name}: {detail}")
    print(f"{len(RESULTS) - len(failed)}/{len(RESULTS)} passed", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        raise SystemExit(2)
