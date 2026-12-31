from pathlib import Path
import pytest
from oxypanel.desktop_build import input_files, record, receipt_path, verify
from oxypanel.distribution import install_pilot
from oxypanel.model import InputError


@pytest.fixture
def build(tmp_path):
    root = tmp_path / "repo"
    for name in (
        "index.html",
        "package.json",
        "package-lock.json",
        "tsconfig.json",
        "vite.config.ts",
        "bundlePlugins.ts",
        "src-tauri/Cargo.toml",
        "src-tauri/Cargo.lock",
        "src-tauri/tauri.conf.json",
        "src-tauri/build.rs",
        "src/main.tsx",
        "public/motif.svg",
        "dist/index.html",
    ):
        path = root / "desktop" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(name)
    binary = root / "desktop/src-tauri/target/debug/acier-corten-desktop"
    binary.parent.mkdir(parents=True)
    binary.write_bytes(b"compiled fixture")
    return root, binary


def test_receipt_refuses_stale_modified_or_unattested_interface(build):
    root, binary = build
    with pytest.raises(InputError, match="build-desktop.sh"):
        verify(root, binary)
    record(root, binary, input_files(root))
    assert verify(root, binary)["native_ui_tested"] is False
    binary.write_bytes(b"different binary")
    with pytest.raises(InputError, match="binaire différent"):
        verify(root, binary)
    record(root, binary, input_files(root))
    (root / "desktop/src/main.tsx").write_text("new interface")
    with pytest.raises(InputError, match="sources plus récentes"):
        verify(root, binary)


def test_a_shared_crate_change_makes_the_binary_stale(build):
    root, binary = build
    crate = root / "crates/acier-worker/src/lib.rs"
    crate.parent.mkdir(parents=True)
    crate.write_text("pub fn a() {}")
    (root / "crates/acier-worker/target/debug").mkdir(parents=True)
    (root / "crates/acier-worker/target/debug/noise").write_text("build output, not an input")
    assert "crates/acier-worker/src/lib.rs" in input_files(root)
    assert not any("target" in name for name in input_files(root))
    record(root, binary, input_files(root))
    crate.write_text("pub fn b() {}")
    with pytest.raises(InputError, match="sources plus récentes"):
        verify(root, binary)


def test_new_asset_and_mid_build_change_require_rebuild(build):
    root, binary = build
    before = input_files(root)
    (root / "desktop/public/new.svg").write_text("new asset")
    with pytest.raises(InputError, match="pendant la construction"):
        record(root, binary, before)
    assert not receipt_path(binary).exists()


@pytest.mark.parametrize("payload", ["[]", "null", "{", '{"schema_version": 2}'])
def test_unreadable_or_future_receipts_are_actionable(build, payload):
    root, binary = build
    receipt_path(binary).write_text(payload)
    with pytest.raises(InputError, match="build-desktop.sh"):
        verify(root, binary)


def test_stale_desktop_refused_before_runtime_changes(build, tmp_path):
    root, binary = build
    calls = []
    prefix = tmp_path / "install"
    with pytest.raises(InputError, match="Interface non vérifiée"):
        install_pilot(root, prefix, base_python=Path("/bin/sh"), run=lambda *args, **kwargs: calls.append(args))
    assert not calls and not prefix.exists()


def test_absent_replacement_cannot_leave_old_interface_active(build, tmp_path):
    root, binary = build
    binary.unlink()
    prefix = tmp_path / "install"
    old = prefix / "bin/acier-corten-desktop.bin"
    old.parent.mkdir(parents=True)
    old.write_bytes(b"old")
    with pytest.raises(InputError, match="ancienne interface"):
        install_pilot(root, prefix, base_python=Path("/bin/sh"))
    assert old.read_bytes() == b"old"
