import json
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from wheat_vision.intake import (
    PLOT_MIN_SHORT_SIDE_PX,
    IntakeError,
    init_manifest,
    inspect_session,
    write_contact_sheet,
)


def _sharp(path: Path, width: int, height: int, xmp: bytes | None = None) -> None:
    image = np.zeros((height, width, 3), dtype=np.uint8)
    image[:, :] = (40, 40, 40)
    image[::2, ::2] = (200, 200, 200)
    image[1::2, 1::2] = (200, 200, 200)
    photo = Image.fromarray(image)
    if path.suffix.lower() == ".png":
        photo.save(path, format="PNG")
        return
    photo.save(path, format="JPEG", quality=95, xmp=xmp)


def _manifest(session: Path, images: list[dict]) -> None:
    document = {
        "version": 1,
        "session": {"id": session.name, "site": None, "notes": None},
        "images": images,
    }
    (session / "manifest.json").write_text(json.dumps(document))


def _entry(name: str, **fields: object) -> dict:
    entry = {
        "id": name,
        "path": name,
        "microplot_id": None,
        "width_m": None,
        "length_m": None,
        "gsd_m": None,
        "growth_stage": None,
        "border_marking": None,
    }
    entry.update(fields)
    return entry


def test_init_lists_files_and_does_not_change_them(tmp_path: Path) -> None:
    photo = tmp_path / "plot.jpg"
    _sharp(photo, 64, 48)
    before = photo.read_bytes()
    manifest = init_manifest(tmp_path)
    assert photo.read_bytes() == before
    document = json.loads(manifest.read_text())
    assert document["images"][0]["path"] == "plot.jpg"
    assert document["images"][0]["width_m"] is None
    with pytest.raises(IntakeError, match="already exists"):
        init_manifest(tmp_path)


def test_plot_candidate_uses_manifest_scale(tmp_path: Path) -> None:
    _sharp(tmp_path / "close.png", 1200, 800)
    _manifest(
        tmp_path,
        [
            _entry(
                "close.png",
                microplot_id="A1",
                width_m=2.0,
                length_m=1.2,
                gsd_m=0.002,
                growth_stage="early tillering",
                border_marking="string",
            )
        ],
    )
    report = inspect_session(tmp_path)
    image = report.images[0]
    assert image.suitability == "plot_candidate"
    assert image.pixels_along_width == pytest.approx(1000)
    assert image.pixels_along_length == pytest.approx(600)
    assert image.scale_source == "manifest"
    assert min(image.pixels_along_width, image.pixels_along_length) >= PLOT_MIN_SHORT_SIDE_PX
    assert report.missing_for_phase_1 == ()


def test_small_plot_is_a_field_overview(tmp_path: Path) -> None:
    _sharp(tmp_path / "high.jpg", 800, 600)
    _manifest(
        tmp_path,
        [_entry("high.jpg", microplot_id="A1", width_m=2.0, length_m=1.5, gsd_m=0.01)],
    )
    image = inspect_session(tmp_path).images[0]
    assert image.pixels_along_width == pytest.approx(200)
    assert image.suitability == "field_overview"


def test_nominal_spacing_comes_only_from_altitude_and_focal_length(tmp_path: Path) -> None:
    packet = (
        b'<x:xmpmeta><rdf:Description drone-dji:RelativeAltitude="90" '
        b'drone-dji:CalibratedFocalLength="3725"/></x:xmpmeta>'
    )
    _sharp(tmp_path / "aerial.jpg", 400, 300, xmp=packet)
    _manifest(tmp_path, [_entry("aerial.jpg")])
    image = inspect_session(tmp_path).images[0]
    assert image.nominal_m_per_px == pytest.approx(90 / 3725)
    assert image.scale_source == "nominal_file"
    assert image.suitability == "field_overview"
    assert image.pixels_along_width is None


def test_ground_level_frame_is_not_a_plot_or_an_overview(tmp_path: Path) -> None:
    packet = (
        b'<x:xmpmeta><rdf:Description drone-dji:RelativeAltitude="0.80" '
        b'drone-dji:CalibratedFocalLength="3725"/></x:xmpmeta>'
    )
    _sharp(tmp_path / "panel.jpg", 400, 300, xmp=packet)
    _manifest(tmp_path, [_entry("panel.jpg", microplot_id="A1", width_m=2, length_m=1)])
    image = inspect_session(tmp_path).images[0]
    assert image.suitability == "not_a_plot_photo"


def test_focal_length_in_millimetres_is_not_a_scale(tmp_path: Path) -> None:
    image = Image.new("RGB", (400, 300), (80, 90, 70))
    exif = image.getexif()
    exif[37386] = 12.3  # FocalLength, millimetres
    path = tmp_path / "phone.jpg"
    image.save(path, format="JPEG", exif=exif)
    _manifest(tmp_path, [_entry("phone.jpg", microplot_id="A1", width_m=2, length_m=1)])
    result = inspect_session(tmp_path).images[0]
    assert result.focal_length is not None
    assert result.nominal_m_per_px is None
    assert result.pixels_along_width is None
    assert result.suitability == "needs_information"


def test_missing_scale_is_not_invented(tmp_path: Path) -> None:
    _sharp(tmp_path / "phone.jpg", 800, 600)
    _manifest(tmp_path, [_entry("phone.jpg", microplot_id="A1", width_m=2, length_m=1)])
    image = inspect_session(tmp_path).images[0]
    assert image.nominal_m_per_px is None
    assert image.pixels_along_width is None
    assert image.suitability == "needs_information"
    assert "scale" in image.missing


def test_spectral_band_is_not_a_plot_photo(tmp_path: Path) -> None:
    band = np.full((32, 24), 4000, dtype=np.uint16)
    Image.fromarray(band).save(tmp_path / "frame_MS_G.TIF")
    _manifest(tmp_path, [_entry("frame_MS_G.TIF")])
    image = inspect_session(tmp_path).images[0]
    assert image.kind == "spectral"
    assert image.suitability == "companion_band"
    assert image.quality_flags == ()


def test_quality_flag_keeps_a_large_plot_in_review(tmp_path: Path) -> None:
    Image.fromarray(np.full((800, 1200, 3), 10, dtype=np.uint8)).save(
        tmp_path / "dark.jpg", format="JPEG"
    )
    _manifest(
        tmp_path,
        [_entry("dark.jpg", microplot_id="A1", width_m=2, length_m=1.2, gsd_m=0.002)],
    )
    image = inspect_session(tmp_path).images[0]
    assert "underexposed" in image.quality_flags
    assert image.suitability == "plot_review"


def test_inspect_does_not_modify_bytes_and_writes_a_sheet(tmp_path: Path) -> None:
    _sharp(tmp_path / "close.jpg", 80, 60)
    _manifest(tmp_path, [_entry("close.jpg")])
    before = (tmp_path / "close.jpg").read_bytes()
    report = inspect_session(tmp_path)
    assert (tmp_path / "close.jpg").read_bytes() == before
    sheet = tmp_path / "sheet.jpg"
    write_contact_sheet(report, tmp_path, sheet)
    assert sheet.is_file()
    assert (tmp_path / "close.jpg").read_bytes() == before


def test_manifest_path_cannot_leave_the_session(tmp_path: Path) -> None:
    outside = tmp_path.parent / "secret.jpg"
    _sharp(outside, 32, 32)
    _manifest(tmp_path, [_entry("../secret.jpg", path="../secret.jpg")])
    image = inspect_session(tmp_path).images[0]
    assert image.suitability == "unreadable"
    assert outside.is_file()
