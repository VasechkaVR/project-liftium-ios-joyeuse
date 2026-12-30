#!/usr/bin/env python3
"""Unpack the local iOS 16 IPSW and joyeuse firmware inputs into ignored dirs.

Defaults to the workstation paths used for the first joyeuse bring-up; override
--ipsw and --backup when reproducing this preparation elsewhere. Requires 7z,
lpunpack and debugfs. No extracted vendor or Apple payload is tracked by Git.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import plistlib
import secrets
import shutil
import struct
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_IPSW = ROOT / "ipsw/iPhone10,3,iPhone10,6_16.7.16_20H392_Restore.ipsw"
DEFAULT_BACKUP = Path("/home/vsc/HHD/RN9P backup/joyeuse-full-2026-11-20-215907")
DEFAULT_LZFSE = Path("/tmp/opencode/lzfse-src/build/bin/lzfse")


def decoder_path() -> str:
    """Return an available LZFSE decoder or fail with an actionable message."""
    configured = os.environ.get("LZFSE")
    if configured:
        return configured
    from_path = shutil.which("lzfse")
    if from_path:
        return from_path
    if DEFAULT_LZFSE.is_file():
        return str(DEFAULT_LZFSE)
    raise SystemExit("missing lzfse; install it or set LZFSE=/path/to/lzfse")


def run(*args: str) -> bytes:
    return subprocess.check_output(args)


def extract_vendor(vendor: Path, source: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(
        prefix=f".{dest.name}.", dir=dest.parent
    ) as scratch:
        temp_dest = Path(scratch) / dest.name
        subprocess.run(
            ["debugfs", "-R", f'dump {source} "{temp_dest}"', str(vendor)],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.PIPE,
        )
        if not temp_dest.is_file() or temp_dest.stat().st_size == 0:
            raise RuntimeError(f"empty or missing vendor file {source}")
        temp_dest.replace(dest)


def sha384(path: Path) -> bytes:
    digest = hashlib.sha384()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(8 * 1024 * 1024), b""):
            digest.update(chunk)
    return digest.digest()


def extract_ipsw_file(
    zf: zipfile.ZipFile, source: str, dest: Path, digest: bytes
) -> None:
    if dest.is_file() and sha384(dest) == digest:
        return
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False) as out:
            temp_path = Path(out.name)
            with zf.open(source) as src:
                shutil.copyfileobj(src, out, length=8 * 1024 * 1024)
        if sha384(temp_path) != digest:
            raise RuntimeError(f"SHA-384 mismatch extracting {source}")
        temp_path.replace(dest)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--ipsw", type=Path, default=DEFAULT_IPSW)
    ap.add_argument("--backup", type=Path, default=DEFAULT_BACKUP)
    a = ap.parse_args()
    ipsw, backup = a.ipsw.resolve(), a.backup.resolve()
    fw, ipsw_dir = ROOT / "fw", ROOT / "ipsw"
    fw.mkdir(exist_ok=True)
    ipsw_dir.mkdir(exist_ok=True)
    if not ipsw.is_file():
        raise SystemExit(f"missing IPSW: {ipsw}")
    with zipfile.ZipFile(ipsw) as zf:
        manifest = plistlib.loads(zf.read("BuildManifest.plist"))
        identity = next(
            x
            for x in manifest["BuildIdentities"]
            if x.get("Info", {}).get("DeviceClass", "").lower() == "d22ap"
        )
        entries = identity["Manifest"]
        dt_entry = entries["DeviceTree"]
        dt_path = dt_entry["Info"]["Path"]
        dt = zf.read(dt_path)
        if hashlib.sha384(dt).digest() != dt_entry["Digest"]:
            raise RuntimeError("DeviceTree IM4P SHA-384 does not match BuildManifest")
        sys.path.insert(0, str(ROOT / "tools"))
        import adt

        # adt.im4p_payload invokes Apple's LZFSE command for this IM4P variant.
        os.environ["LZFSE"] = decoder_path()
        payload, info = adt.im4p_payload(dt)
        if info["encrypted"] or info["type"] != "dtre":
            raise RuntimeError(f"unexpected D22 device tree payload: {info}")
        try:
            adt.parse(payload)
        except (ValueError, struct.error) as error:
            raise RuntimeError(
                "decoded D22 IM4P is not a valid serialized Apple Device Tree"
            ) from error
        (fw / "d22ap.adt").write_bytes(payload)
        for key, name in (
            ("OS", "OS.dmg"),
            ("Cryptex1,SystemOS", "SystemOS.dmg"),
            ("Cryptex1,AppOS", "AppOS.dmg"),
        ):
            image_entry = entries[key]
            path = image_entry["Info"]["Path"]
            dst = ipsw_dir / name
            extract_ipsw_file(zf, path, dst, image_entry["Digest"])
            print(f"{dst}: {dst.stat().st_size} bytes (from {path})")
        print(f"{fw / 'd22ap.adt'}: {len(payload)} bytes (IM4P {info['type']})")

    super_img = backup / "super.img"
    modem = backup / "modem.img"
    if not all(p.is_file() for p in (super_img, modem)):
        raise SystemExit(f"backup needs super.img and modem.img: {backup}")
    vendor = ROOT / "out/local-vendor.img"
    vendor.parent.mkdir(exist_ok=True)
    # Always refresh the ignored extraction: backup images may have changed.
    vendor.unlink(missing_ok=True)
    extracted_vendor = vendor.parent / "vendor.img"
    extracted_vendor.unlink(missing_ok=True)
    subprocess.run(
        ["lpunpack", "-p", "vendor", str(super_img), str(vendor.parent)], check=True
    )
    if not extracted_vendor.is_file() or extracted_vendor.stat().st_size == 0:
        raise RuntimeError("lpunpack did not produce a non-empty vendor.img")
    extracted_vendor.replace(vendor)
    for source, name in {
        "/firmware/focaltech_ts_fw_huaxing.bin": "focaltech_ts_fw_huaxing.bin",
        "/firmware/aw8624_haptic.bin": "aw8624_haptic.bin",
        "/firmware/a618_gmu.bin": "a618_gmu.bin",
        "/firmware/a630_sqe.fw": "a630_sqe.fw",
        "/firmware/a615_zap.mdt": "a615_zap.mdt",
        "/firmware/a615_zap.b02": "a615_zap.b02",
    }.items():
        extract_vendor(vendor, source, fw / name)

    listing = run("7z", "l", "-slt", str(modem)).decode(errors="replace")
    paths = []
    for line in listing.splitlines():
        if line.startswith("Path = image/"):
            path = line.removeprefix("Path = ")
            base = Path(path).name
            if base.startswith("adsp") or base == "wlanmdsp.mbn":
                paths.append(path)
    if not paths or "image/wlanmdsp.mbn" not in paths:
        raise RuntimeError("modem.img is missing ADSP files or wlanmdsp.mbn")
    for path in paths:
        (fw / Path(path).name).write_bytes(run("7z", "e", "-so", str(modem), path))
    print(f"Extracted {len(paths)} ADSP/WLAN modem files")

    # Persist contains private phone data. The task permits valid generated
    # addresses; use random locally administered unicast addresses instead.
    for name in ("wifi-mac.bin", "bluetooth-mac.bin"):
        address = b"\x02" + secrets.token_bytes(5)
        (fw / name).write_bytes(address)
        print(
            f"{fw / name}: generated local unicast MAC (sha256 {hashlib.sha256(address).hexdigest()[:12]})"
        )

    adreno_names = ("a618_gmu.bin", "a630_sqe.fw", "a615_zap.mdt", "a615_zap.b02")
    for name in adreno_names:
        data = (fw / name).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        print(f"{name} sha256={digest} size={len(data):#x}")
    if (fw / "a615_zap.mdt").stat().st_size != 0x1ACC:
        raise RuntimeError("a615_zap.mdt has an unexpected size")
    if (fw / "a615_zap.b02").stat().st_size != 0x7C0:
        raise RuntimeError("a615_zap.b02 has an unexpected size")


if __name__ == "__main__":
    main()
