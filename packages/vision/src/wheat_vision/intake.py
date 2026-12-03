"""Inspect an incoming photo set without changing the files.

Suitability is a review label. It is not a measurement of cover, rows, gaps, or plants.
A nominal ground spacing taken from altitude and focal length is not a plot calibration.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError
from PIL.ExifTags import GPSTAGS, TAGS

from wheat_vision.capture import read_xmp_attributes
from wheat_vision.io import ImageReadError, load_rgb
from wheat_vision.quality import NOTES, QualityReport, assess_quality

# Provisional review bar, not a field-validated resolution requirement.
# Below this, a stated plot is only an overview inside the frame.
PLOT_MIN_SHORT_SIDE_PX = 400
# Relative altitude at or above this, with no usable plot size, is an aerial overview.
AERIAL_OVERVIEW_M = 10.0
GROUND_LEVEL_M = 3.0
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".webp", ".heic"}

SUITABILITY_NOTES = (
    "Labels are for intake review. Blur and exposure use provisional thresholds. "
    "A nominal spacing from altitude and focal length is not a plot calibration. "
    + NOTES
)


class IntakeError(ValueError):
    """The incoming folder or manifest cannot be used."""


@dataclass(frozen=True)
class ImageIntake:
    id: str
    path: str
    kind: str
    suitability: str
    reasons: tuple[str, ...]
    width_px: int | None
    height_px: int | None
    stored_width_px: int | None
    stored_height_px: int | None
    mode: str | None
    format: str | None
    camera_make: str | None
    camera_model: str | None
    captured_at_exif: str | None
    focal_length: str | None
    exposure_time: str | None
    f_number: str | None
    iso: str | None
    gps_latitude: float | None
    gps_longitude: float | None
    relative_altitude_m: float | None
    stated_gsd_m: float | None
    nominal_m_per_px: float | None
    scale_m_per_px: float | None
    scale_source: str | None
    microplot_id: str | None
    width_m: float | None
    length_m: float | None
    pixels_along_width: float | None
    pixels_along_length: float | None
    quality_flags: tuple[str, ...]
    blur_variance: float | None
    mean_luminance: float | None
    missing: tuple[str, ...]
    band_name: str | None


@dataclass(frozen=True)
class IntakeReport:
    session_id: str
    notes: str
    images: tuple[ImageIntake, ...]
    missing_for_phase_1: tuple[str, ...]

    def to_json(self) -> str:
        payload = asdict(self)
        payload["images"] = [asdict(image) for image in self.images]
        return json.dumps(payload, indent=2) + "\n"


def init_manifest(session_dir: Path) -> Path:
    """Write a manifest of null fields for image files already in the folder.

    Existing files are not moved or rewritten. An existing manifest is left as it is.
    """
    session_dir = Path(session_dir)
    session_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = session_dir / "manifest.json"
    if manifest_path.exists():
        raise IntakeError(f"{manifest_path} already exists and was not changed.")
    images = []
    for path in _image_files(session_dir):
        images.append(
            {
                "id": path.stem,
                "path": path.name,
                "microplot_id": None,
                "width_m": None,
                "length_m": None,
                "row_count": None,
                "row_spacing_m": None,
                "gsd_m": None,
                "growth_stage": None,
                "border_marking": None,
                "captured_at": None,
                "camera_notes": None,
            }
        )
    document = {
        "version": 1,
        "session": {"id": session_dir.name, "site": None, "notes": None},
        "images": images,
    }
    manifest_path.write_text(json.dumps(document, indent=2) + "\n")
    return manifest_path


def inspect_session(session_dir: Path) -> IntakeReport:
    """Read the manifest and the photographs. No file in the session is modified."""
    session_dir = Path(session_dir)
    manifest_path = session_dir / "manifest.json"
    if not manifest_path.is_file():
        raise IntakeError(f"No manifest.json in {session_dir}.")
    document = json.loads(manifest_path.read_text())
    if document.get("version") != 1:
        raise IntakeError("Only manifest version 1 is supported.")
    session = document.get("session") or {}
    session_id = session.get("id") or session_dir.name
    entries = document.get("images")
    if not isinstance(entries, list):
        raise IntakeError("manifest.json has no images list.")

    images = tuple(_inspect_entry(session_dir, entry) for entry in entries)
    return IntakeReport(
        session_id=str(session_id),
        notes=SUITABILITY_NOTES,
        images=images,
        missing_for_phase_1=_session_gaps(images),
    )


def write_contact_sheet(report: IntakeReport, session_dir: Path, destination: Path) -> None:
    """Write a review sheet of display copies. Originals are not opened for writing."""
    thumbs: list[tuple[Image.Image, str]] = []
    for item in report.images:
        source = _safe_path(session_dir, item.path)
        if source is None or not source.is_file() or item.kind == "unreadable":
            continue
        preview = _preview(source, item.kind)
        if preview is None:
            continue
        thumbs.append((preview, f"{item.id}\n{item.suitability}"))
    sheet = _compose_sheet(thumbs)
    destination.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(destination, quality=85)


def render_markdown(report: IntakeReport) -> str:
    lines = [
        f"# Intake {report.session_id}",
        "",
        report.notes,
        "",
        "## Images",
        "",
    ]
    if not report.images:
        lines.append("The manifest lists no images.")
        lines.append("")
    for item in report.images:
        lines.append(f"### {item.id}")
        lines.append("")
        lines.append(f"- File: `{item.path}`")
        lines.append(f"- Kind: {item.kind}")
        lines.append(f"- Suitability: {item.suitability}")
        if item.width_px and item.height_px:
            lines.append(f"- Upright size: {item.width_px}×{item.height_px}")
        camera = " ".join(part for part in (item.camera_make, item.camera_model) if part)
        if camera:
            lines.append(f"- Camera: {camera}")
        if item.captured_at_exif:
            lines.append(f"- EXIF time: {item.captured_at_exif}")
        if item.relative_altitude_m is not None:
            lines.append(f"- Relative altitude in the file: {item.relative_altitude_m:.2f} m")
        if item.scale_m_per_px is not None and item.scale_source:
            lines.append(
                f"- Scale used: {item.scale_m_per_px:.5f} m/px ({item.scale_source})"
            )
        if item.pixels_along_width is not None and item.pixels_along_length is not None:
            lines.append(
                "- Pixels across the stated plot: "
                f"{item.pixels_along_width:.0f} along width, "
                f"{item.pixels_along_length:.0f} along length"
            )
        if item.quality_flags:
            lines.append(f"- Quality flags: {', '.join(item.quality_flags)}")
        if item.missing:
            lines.append(f"- Missing: {', '.join(item.missing)}")
        for reason in item.reasons:
            lines.append(f"- {reason}")
        lines.append("")
    lines.append("## Still needed before Phase 1 interpretation")
    lines.append("")
    if report.missing_for_phase_1:
        for gap in report.missing_for_phase_1:
            lines.append(f"- {gap}")
    else:
        lines.append("- None of the tracked intake fields were blank on the listed frames.")
    lines.append("")
    return "\n".join(lines)


def _inspect_entry(session_dir: Path, entry: object) -> ImageIntake:
    if not isinstance(entry, dict) or not entry.get("id") or not entry.get("path"):
        raise IntakeError("Each image needs an id and a path.")
    image_id = str(entry["id"])
    rel = str(entry["path"])
    source = _safe_path(session_dir, rel)
    stated_gsd = _optional_float(entry.get("gsd_m"))
    width_m = _optional_float(entry.get("width_m"))
    length_m = _optional_float(entry.get("length_m"))
    microplot_id = entry.get("microplot_id")
    microplot_id = str(microplot_id) if microplot_id else None

    if source is None or not source.is_file():
        return _blank(
            image_id,
            rel,
            "unreadable",
            ("The path is missing or it leaves the session folder.",),
            stated_gsd,
            width_m,
            length_m,
            microplot_id,
        )

    before = source.read_bytes()
    try:
        facts = _read_facts(source)
    finally:
        if source.read_bytes() != before:
            raise IntakeError(f"Intake changed {source.name}, which is not allowed.")

    kind = facts["kind"]
    quality: QualityReport | None = facts["quality"]
    nominal = facts["nominal_m_per_px"]
    altitude = facts["relative_altitude_m"]
    scale, scale_source = _choose_scale(stated_gsd, nominal)
    pixels_w, pixels_l = _plot_pixels(width_m, length_m, scale)
    missing = _missing_fields(
        microplot_id,
        width_m,
        length_m,
        scale,
        entry.get("growth_stage"),
        entry.get("border_marking"),
    )
    suitability, reasons = _classify(
        kind=kind,
        width_px=facts["width_px"],
        height_px=facts["height_px"],
        altitude=altitude,
        pixels_w=pixels_w,
        pixels_l=pixels_l,
        scale_source=scale_source,
        microplot_id=microplot_id,
        width_m=width_m,
        length_m=length_m,
        flags=() if quality is None else quality.flags,
        band_name=facts["band_name"],
    )
    return ImageIntake(
        id=image_id,
        path=rel,
        kind=kind,
        suitability=suitability,
        reasons=reasons,
        width_px=facts["width_px"],
        height_px=facts["height_px"],
        stored_width_px=facts["stored_width_px"],
        stored_height_px=facts["stored_height_px"],
        mode=facts["mode"],
        format=facts["format"],
        camera_make=facts["camera_make"],
        camera_model=facts["camera_model"],
        captured_at_exif=facts["captured_at_exif"],
        focal_length=facts["focal_length"],
        exposure_time=facts["exposure_time"],
        f_number=facts["f_number"],
        iso=facts["iso"],
        gps_latitude=facts["gps_latitude"],
        gps_longitude=facts["gps_longitude"],
        relative_altitude_m=altitude,
        stated_gsd_m=stated_gsd,
        nominal_m_per_px=nominal,
        scale_m_per_px=scale,
        scale_source=scale_source,
        microplot_id=microplot_id,
        width_m=width_m,
        length_m=length_m,
        pixels_along_width=pixels_w,
        pixels_along_length=pixels_l,
        quality_flags=() if quality is None else quality.flags,
        blur_variance=None if quality is None else quality.blur_variance,
        mean_luminance=None if quality is None else quality.mean_luminance,
        missing=missing,
        band_name=facts["band_name"],
    )


def _classify(
    *,
    kind: str,
    width_px: int | None,
    height_px: int | None,
    altitude: float | None,
    pixels_w: float | None,
    pixels_l: float | None,
    scale_source: str | None,
    microplot_id: str | None,
    width_m: float | None,
    length_m: float | None,
    flags: tuple[str, ...],
    band_name: str | None,
) -> tuple[str, tuple[str, ...]]:
    if kind == "unreadable":
        return "unreadable", ("The file could not be decoded.",)
    if kind == "spectral":
        name = band_name or "one spectral band"
        return (
            "companion_band",
            (
                f"This file is {name}, a single-band frame. "
                "It is not a plot photograph on its own.",
            ),
        )
    if altitude is not None and altitude < GROUND_LEVEL_M:
        return (
            "not_a_plot_photo",
            (
                f"Relative altitude in the file is {altitude:.2f} m. "
                "That is a ground-level frame, not a microplot view and not a field overview.",
            ),
        )
    if pixels_w is not None and pixels_l is not None and width_px and height_px:
        fits = (pixels_w <= width_px and pixels_l <= height_px) or (
            pixels_w <= height_px and pixels_l <= width_px
        )
        if not fits:
            return (
                "needs_information",
                (
                    "The stated plot size and scale do not fit in this photograph. "
                    "The scale or the plot dimensions need to be checked.",
                ),
            )
        short_side = min(pixels_w, pixels_l)
        scale_note = _scale_sentence(scale_source)
        if short_side < PLOT_MIN_SHORT_SIDE_PX:
            return (
                "field_overview",
                (
                    f"The stated plot would be about {short_side:.0f} pixels on its shorter side. "
                    f"That is below the provisional {PLOT_MIN_SHORT_SIDE_PX} pixel review bar, "
                    "so the frame is a field overview rather than a plot photograph. "
                    + scale_note,
                ),
            )
        if not microplot_id:
            return (
                "needs_information",
                (
                    f"The stated plot would be about {short_side:.0f} pixels on its shorter side, "
                    "but no microplot id was supplied.",
                ),
            )
        if flags:
            return (
                "plot_review",
                (
                    f"The stated plot would be about {short_side:.0f} pixels on its shorter side. "
                    "Quality flags need a look before it is used as a plot frame. " + scale_note,
                ),
            )
        return (
            "plot_candidate",
            (
                f"The stated plot would be about {short_side:.0f} pixels on its shorter side, "
                "and the color frame has no quality flags. " + scale_note,
            ),
        )
    if altitude is not None and altitude >= AERIAL_OVERVIEW_M:
        return (
            "field_overview",
            (
                f"Relative altitude in the file is {altitude:.1f} m. "
                "Plot dimensions or a scale were not both available, "
                "so this stays a field overview.",
            ),
        )
    missing_bits = []
    if width_m is None or length_m is None:
        missing_bits.append("plot length and width")
    if scale_source is None:
        missing_bits.append("a scale")
    joined = " and ".join(missing_bits) if missing_bits else "plot identity"
    return (
        "needs_information",
        (f"Cannot place this frame: {joined} was not supplied and was not in the file.",),
    )


def _scale_sentence(scale_source: str | None) -> str:
    if scale_source == "manifest":
        return "The scale is the gsd_m value in the manifest."
    if scale_source == "nominal_file":
        return (
            "The spacing is nominal, from the altitude and focal length stored in the file, "
            "not a plot calibration."
        )
    return ""


def _choose_scale(
    stated_gsd: float | None, nominal: float | None
) -> tuple[float | None, str | None]:
    if stated_gsd is not None and stated_gsd > 0:
        return stated_gsd, "manifest"
    if nominal is not None and nominal > 0:
        return nominal, "nominal_file"
    return None, None


def _plot_pixels(
    width_m: float | None, length_m: float | None, scale: float | None
) -> tuple[float | None, float | None]:
    if width_m is None or length_m is None or scale is None or scale <= 0:
        return None, None
    if width_m <= 0 or length_m <= 0:
        return None, None
    return width_m / scale, length_m / scale


def _missing_fields(
    microplot_id: str | None,
    width_m: float | None,
    length_m: float | None,
    scale: float | None,
    growth_stage: object,
    border_marking: object,
) -> tuple[str, ...]:
    missing: list[str] = []
    if not microplot_id:
        missing.append("microplot_id")
    if width_m is None:
        missing.append("width_m")
    if length_m is None:
        missing.append("length_m")
    if scale is None:
        missing.append("scale")
    if not growth_stage:
        missing.append("growth_stage")
    if not border_marking:
        missing.append("border_marking")
    return tuple(missing)


def _session_gaps(images: tuple[ImageIntake, ...]) -> tuple[str, ...]:
    gaps: list[str] = []
    if not images:
        gaps.append("No photographs are listed in the manifest.")
        return tuple(gaps)
    if any("growth_stage" in image.missing for image in images):
        gaps.append("Growth stage for the photographed plots.")
    if any("border_marking" in image.missing for image in images):
        gaps.append("What marks the plot edge in the photographs.")
    if any(image.suitability == "needs_information" for image in images):
        gaps.append("Plot id, length, width, or a scale for frames that are not yet placed.")
    if not any(image.suitability == "plot_candidate" for image in images):
        gaps.append("At least one color frame that can be reviewed as a single microplot.")
    return tuple(gaps)


def _read_facts(path: Path) -> dict:
    facts: dict = {
        "kind": "unreadable",
        "width_px": None,
        "height_px": None,
        "stored_width_px": None,
        "stored_height_px": None,
        "mode": None,
        "format": None,
        "camera_make": None,
        "camera_model": None,
        "captured_at_exif": None,
        "focal_length": None,
        "exposure_time": None,
        "f_number": None,
        "iso": None,
        "gps_latitude": None,
        "gps_longitude": None,
        "relative_altitude_m": None,
        "nominal_m_per_px": None,
        "quality": None,
        "band_name": None,
    }
    try:
        with Image.open(path) as image:
            facts["format"] = image.format
            facts["mode"] = image.mode
            facts["stored_width_px"] = image.size[0]
            facts["stored_height_px"] = image.size[1]
            exif = image.getexif()
            _fill_exif(facts, exif)
            xmp = read_xmp_attributes(path.read_bytes())
            altitude = _float_or_none(xmp.get("RelativeAltitude"))
            focal_px = _float_or_none(xmp.get("CalibratedFocalLength"))
            facts["relative_altitude_m"] = altitude
            if altitude is not None and focal_px is not None and focal_px > 0:
                facts["nominal_m_per_px"] = altitude / focal_px
            facts["band_name"] = xmp.get("BandName")
            if not facts["camera_model"]:
                facts["camera_model"] = xmp.get("Model")
            if image.mode in {"I;16", "I;16B", "I"} or (
                image.mode == "L" and path.suffix.lower() in {".tif", ".tiff"}
            ):
                facts["kind"] = "spectral"
                facts["width_px"] = image.size[0]
                facts["height_px"] = image.size[1]
                return facts
    except (UnidentifiedImageError, OSError):
        return facts

    try:
        rgb = load_rgb(path)
    except ImageReadError:
        return facts
    quality = assess_quality(rgb)
    facts["kind"] = "color"
    facts["width_px"] = quality.width_px
    facts["height_px"] = quality.height_px
    facts["quality"] = quality
    return facts


def _fill_exif(facts: dict, exif) -> None:
    if not exif:
        return
    named = {TAGS.get(key, str(key)): value for key, value in exif.items()}
    facts["camera_make"] = _text(named.get("Make"))
    facts["camera_model"] = _text(named.get("Model"))
    facts["captured_at_exif"] = _text(named.get("DateTimeOriginal") or named.get("DateTime"))
    facts["focal_length"] = _text(named.get("FocalLength"))
    facts["exposure_time"] = _text(named.get("ExposureTime"))
    facts["f_number"] = _text(named.get("FNumber"))
    facts["iso"] = _text(named.get("ISOSpeedRatings"))
    gps = exif.get_ifd(0x8825) if hasattr(exif, "get_ifd") else None
    if not gps:
        return
    decoded = {GPSTAGS.get(key, str(key)): value for key, value in gps.items()}
    facts["gps_latitude"] = _gps_degrees(decoded.get("GPSLatitude"), decoded.get("GPSLatitudeRef"))
    facts["gps_longitude"] = _gps_degrees(
        decoded.get("GPSLongitude"), decoded.get("GPSLongitudeRef")
    )


def _preview(path: Path, kind: str) -> Image.Image | None:
    try:
        with Image.open(path) as image:
            if kind == "spectral":
                array = np.asarray(image).astype(np.float32)
                low, high = np.percentile(array, (2, 98))
                scaled = np.clip((array - low) / (high - low + 1e-6), 0, 1)
                preview = Image.fromarray((scaled * 255).astype(np.uint8))
            else:
                preview = ImageOps.exif_transpose(image).convert("RGB")
            preview.thumbnail((240, 240))
            return preview.copy()
    except (UnidentifiedImageError, OSError, ValueError):
        return None


def _compose_sheet(thumbs: list[tuple[Image.Image, str]]) -> Image.Image:
    if not thumbs:
        sheet = Image.new("RGB", (640, 120), (20, 32, 28))
        ImageDraw.Draw(sheet).text((16, 48), "No readable images", fill=(220, 245, 230))
        return sheet
    columns = 4
    cell_w, cell_h = 260, 300
    rows = (len(thumbs) + columns - 1) // columns
    sheet = Image.new("RGB", (columns * cell_w, rows * cell_h), (12, 22, 18))
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    for index, (thumb, label) in enumerate(thumbs):
        column = index % columns
        row = index // columns
        x = column * cell_w + 10
        y = row * cell_h + 10
        sheet.paste(thumb, (x, y))
        draw.text((x, y + 248), label, fill=(220, 245, 230), font=font)
    return sheet


def _blank(
    image_id: str,
    rel: str,
    suitability: str,
    reasons: tuple[str, ...],
    stated_gsd: float | None,
    width_m: float | None,
    length_m: float | None,
    microplot_id: str | None,
) -> ImageIntake:
    return ImageIntake(
        id=image_id,
        path=rel,
        kind="unreadable",
        suitability=suitability,
        reasons=reasons,
        width_px=None,
        height_px=None,
        stored_width_px=None,
        stored_height_px=None,
        mode=None,
        format=None,
        camera_make=None,
        camera_model=None,
        captured_at_exif=None,
        focal_length=None,
        exposure_time=None,
        f_number=None,
        iso=None,
        gps_latitude=None,
        gps_longitude=None,
        relative_altitude_m=None,
        stated_gsd_m=stated_gsd,
        nominal_m_per_px=None,
        scale_m_per_px=None,
        scale_source=None,
        microplot_id=microplot_id,
        width_m=width_m,
        length_m=length_m,
        pixels_along_width=None,
        pixels_along_length=None,
        quality_flags=(),
        blur_variance=None,
        mean_luminance=None,
        missing=_missing_fields(microplot_id, width_m, length_m, stated_gsd, None, None),
        band_name=None,
    )


def _image_files(session_dir: Path) -> list[Path]:
    return sorted(
        path
        for path in session_dir.iterdir()
        if path.is_file() and path.suffix.lower() in IMAGE_SUFFIXES
    )


def _safe_path(session_dir: Path, rel: str) -> Path | None:
    root = session_dir.resolve()
    candidate = (session_dir / rel).resolve()
    if candidate != root and root not in candidate.parents:
        return None
    return candidate


def _optional_float(value: object) -> float | None:
    if value is None or value == "":
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _float_or_none(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value)
    except ValueError:
        return None


def _text(value: object) -> str | None:
    if value is None:
        return None
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    text = str(value).strip().strip("\x00")
    return text or None


def _gps_degrees(value: object, ref: object) -> float | None:
    if not isinstance(value, tuple) or len(value) < 3:
        return None
    try:
        degrees, minutes, seconds = (float(part) for part in value[:3])
    except (TypeError, ValueError):
        return None
    signed = degrees + minutes / 60 + seconds / 3600
    if ref in {"S", "W"}:
        signed = -signed
    return signed
