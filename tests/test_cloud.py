from pathlib import Path

from rot.core.cloud import cloud_kind, cloud_roots


def test_cloud_kind_matches_macos_cloud_folders(tmp_path: Path):
    icloud = tmp_path / "Mobile Documents"
    cloud_storage = tmp_path / "CloudStorage"
    roots = (icloud, cloud_storage)

    assert cloud_kind(icloud / "project", roots) == "cloud"
    assert cloud_kind(cloud_storage / "Drive" / "project", roots) == "cloud"
    assert cloud_kind(tmp_path / "Desktop" / "project", roots) == "local"


def test_cloud_roots_cover_icloud_and_cloudstorage():
    roots = cloud_roots(Path("/Users/example"))

    assert roots == (
        Path("/Users/example/Library/Mobile Documents"),
        Path("/Users/example/Library/CloudStorage"),
    )
