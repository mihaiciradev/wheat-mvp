"""Plant counting, weed exclusion and microplot comparison for the December test flight.

Classical image processing only. Usage:
    python microparcele.py <flight-folder> <output-folder>
Writes <output-folder>/microparcele.json and <output-folder>/figuri_microparcele/*.jpg.

Rules used, all geometric, none learned:
- green = ExG above a fixed threshold and G > R (straw and soil fail the second test);
- green patches smaller than 25 mm2 are set aside as specks too small to judge;
- rows = peaks of the green profile across the rows;
- crop = a green patch that touches the row core (1.5 cm either side of the row line);
- weed = a compact green patch that does not touch any row core;
- uncertain = a long thin patch off the rows (a leaning wheat leaf or a grass weed);
- plant clump = a separate run of crop along the row core, in 5 mm steps.
"""

import glob
import json
import math
import os
import re
import sys

import cv2
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
FIG = os.path.join(OUT, "figuri_microparcele")
os.makedirs(FIG, exist_ok=True)
F_FOTO = 3725.15
F_VIDEO = 540 / math.tan(math.radians(22.9))
CORE_CM = 1.5
MIN_MM2 = 25.0
THR_FOTO = 0.06
THR_VIDEO = 0.04  # video colours are compressed and paler; 0.06 drops most leaves
R = {"reguli": __doc__.split("none learned:")[1].strip()}


def meta(path):
    d = open(path, "rb").read(2_000_000)
    return {k.decode(): v.decode() for k, v in re.findall(rb'drone-dji:(\w+)="([^"]*)"', d)}


def green(bgr, thr):
    f = bgr.astype(np.float32)
    b, g, r = cv2.split(f)
    exg = (2 * g - r - b) / (b + g + r + 1e-6)
    return ((exg > thr) & (g > r)).astype(np.uint8)


def drop_specks(mask, px_cm):
    """Remove patches under MIN_MM2. Returns the cleaned mask and the removed specks."""
    min_px = max(2, int(MIN_MM2 / (px_cm * 10) ** 2))
    n, lab, st, _ = cv2.connectedComponentsWithStats(mask, connectivity=8)
    keep = st[:, cv2.CC_STAT_AREA] >= min_px
    keep[0] = False
    big = keep[lab].astype(np.uint8)
    return big, ((mask > 0) & (big == 0)).astype(np.uint8)


def save(name, img, width=1600):
    h, w = img.shape[:2]
    if w > width:
        img = cv2.resize(img, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(FIG, name), img, [cv2.IMWRITE_JPEG_QUALITY, 84])
    return name


def peaks(p, mind, rel):
    """Local maxima at least `mind` apart and above `rel` times the 90th percentile."""
    cand = [i for i in range(1, len(p) - 1) if p[i] >= p[i - 1] and p[i] > p[i + 1]]
    cand.sort(key=lambda i: -p[i])
    floor = rel * np.percentile(p, 90)
    keep = []
    for i in cand:
        if p[i] >= floor and all(abs(i - j) >= mind for j in keep):
            keep.append(i)
    return sorted(keep)


def row_angle(mask, span=20):
    """Angle (deg) that makes rows horizontal, and the profile variance it reaches."""
    small = cv2.resize(mask.astype(np.float32), None, fx=0.25, fy=0.25)
    h, w = small.shape
    best = (0.0, -1.0)
    for a in np.arange(-span, span + 0.01, 0.5):
        M = cv2.getRotationMatrix2D((w / 2, h / 2), a, 1)
        r = cv2.warpAffine(small, M, (w, h))
        v = float(r[h // 5 : -h // 5, w // 5 : -w // 5].mean(1).var())
        if v > best[1]:
            best = (float(a), v)
    return best


def level(img, mask, angle):
    h, w = mask.shape
    M = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    m = cv2.warpAffine(mask, M, (w, h), flags=cv2.INTER_NEAREST)
    im = cv2.warpAffine(img, M, (w, h))
    cut = int(abs(math.tan(math.radians(angle))) * max(h, w) / 2) + 2
    return im[cut : h - cut, cut : w - cut], m[cut : h - cut, cut : w - cut]


def find_rows(mask, px_cm):
    prof = mask.mean(1)
    k = max(3, int(2 / px_cm))
    prof = np.convolve(prof, np.ones(k) / k, "same")
    return peaks(prof, int(8 / px_cm), 0.2)


def split(mask, ys, px_cm):
    """Crop = patches touching a row core; weed = the other patches."""
    core = np.zeros_like(mask)
    half = max(1, int(CORE_CM / px_cm))
    for y in ys:
        core[max(0, y - half) : y + half + 1] = 1
    n, lab = cv2.connectedComponents(mask, connectivity=8)
    touch = np.zeros(n, bool)
    touch[np.unique(lab[(core > 0) & (mask > 0)])] = True
    touch[0] = False
    thin = np.zeros(n, bool)
    for i in np.where(~touch)[0][1:] if n > 1 else []:
        pts = np.column_stack(np.where(lab == i))
        if len(pts) < 5:
            continue
        (_, _), (w_, h_), _ = cv2.minAreaRect(pts.astype(np.float32))
        thin[i] = max(w_, h_) > 4 * max(1.0, min(w_, h_))
    on = mask > 0
    crop = (touch[lab] & on).astype(np.uint8)
    weed = ((~touch[lab]) & (~thin[lab]) & on).astype(np.uint8)
    unsure = ((~touch[lab]) & thin[lab] & on).astype(np.uint8)
    return crop, weed, unsure


def row_stats(crop, y, px_cm, x0=0, x1=None, valid=None):
    """Continuity, clumps and gaps along one row, in 5 mm steps (only where `valid`)."""
    half = max(1, int(CORE_CM / px_cm))
    line = crop[max(0, y - half) : y + half + 1, x0:x1].any(0)
    step = max(1, int(round(0.5 / px_cm)))
    nb = line.size // step
    bins = line[: nb * step].reshape(nb, step).any(1)
    if valid is not None:
        ok = valid[y, x0:x1][: nb * step].reshape(nb, step).all(1)
        bins = bins[ok]
        nb = len(bins)
        if nb == 0:
            return None
    clumps = int(bins[0]) + int(np.sum(bins[1:] & ~bins[:-1]))
    gaps, g = [], 0
    for b in bins:
        if not b:
            g += 1
        elif g:
            gaps.append(g)
            g = 0
    if g:
        gaps.append(g)
    length_m = nb * step * px_cm / 100
    return {
        "lungime_m": round(length_m, 2),
        "continuitate_pct": round(100 * float(bins.mean()), 1),
        "smocuri": clumps,
        "smocuri_pe_m": round(clumps / max(length_m, 1e-6), 1),
        "goluri_peste_10cm": sum(1 for x in gaps if x * 0.5 >= 10),
        "starts": [int(i * step) for i in range(1, nb) if bins[i] and not bins[i - 1]]
        + ([0] if bins[0] else []),
    }


def overlay(img, crop, weed, specks, ys, px_cm, unsure=None):
    o = img.copy()
    if unsure is not None:
        o[unsure > 0] = (0.3 * o[unsure > 0] + 0.7 * np.array([255, 190, 0])).astype(np.uint8)
    o[specks > 0] = (0.5 * o[specks > 0] + 0.5 * np.array([200, 200, 200])).astype(np.uint8)
    o[crop > 0] = (0.35 * o[crop > 0] + 0.65 * np.array([40, 230, 60])).astype(np.uint8)
    o[weed > 0] = (0.2 * o[weed > 0] + 0.8 * np.array([255, 40, 255])).astype(np.uint8)
    for y in ys:
        cv2.line(o, (0, y), (o.shape[1], y), (0, 220, 255), max(1, int(0.15 / px_cm)))
    return o


def pct(x):
    return round(100 * float(np.mean(x)), 2)


# ---------------------------------------------------------------- A. nadir close photos
R["foto"] = []
for cid in ["0003", "0008", "0009", "0010", "0011", "0012", "0013"]:
    f = glob.glob(os.path.join(SRC, f"DJI_*_{cid}_D.JPG"))[0]
    alt = float(meta(f)["RelativeAltitude"])
    px_cm = alt / F_FOTO * 100
    im = cv2.imread(f)
    H, W = im.shape[:2]
    im = im[int(H * 0.12) : int(H * 0.88), int(W * 0.12) : int(W * 0.88)]  # vignetted corners out
    raw = green(im, THR_FOTO)
    a, _ = row_angle(raw)
    im, raw = level(im, raw, a)
    m, specks = drop_specks(raw, px_cm)
    ys = find_rows(m, px_cm)
    crop, weed, unsure = split(m, ys, px_cm)
    rows = [row_stats(crop, y, px_cm) for y in ys]
    total_len = sum(r["lungime_m"] for r in rows)
    rec = {
        "id": cid,
        "alt_m": round(alt, 2),
        "mm_pe_pixel": round(px_cm * 10, 2),
        "suprafata_m2": round(m.size * (px_cm / 100) ** 2, 2),
        "randuri": len(ys),
        "distante_cm": [round((b - a_) * px_cm, 1) for a_, b in zip(ys, ys[1:])],
        "cultura_pct": pct(crop),
        "buruieni_pct": pct(weed),
        "nesigur_pct": pct(unsure),
        "pete_mici_pct": pct(specks),
        "buruieni_din_verde_pct": round(100 * weed.sum() / max(1, m.sum()), 1),
        "nesigur_din_verde_pct": round(100 * unsure.sum() / max(1, m.sum()), 1),
        "smocuri_pe_m": round(sum(r["smocuri"] for r in rows) / max(total_len, 0.01), 1),
        "continuitate_pct": round(float(np.mean([r["continuitate_pct"] for r in rows])), 1)
        if rows
        else None,
        "randuri_detaliu": [
            {k: v for k, v in r.items() if k != "starts"} | {"y_cm": round(y * px_cm, 1)}
            for r, y in zip(rows, ys)
        ],
    }
    ov = overlay(im, crop, weed, specks, ys, px_cm, unsure)
    rec["figura"] = save(f"foto_{cid}.jpg", ov)
    # 50 cm of the best row, clumps numbered, for a manual count to compare against
    if rows:
        j = int(np.argmax([r["continuitate_pct"] for r in rows]))
        y = ys[j]
        L = int(50 / px_cm)
        x0 = (ov.shape[1] - L) // 2
        band = int(6 / px_cm)
        z = im[max(0, y - band) : y + band, x0 : x0 + L].copy()
        st = row_stats(crop, y, px_cm, x0, x0 + L)
        zo = overlay(
            z,
            crop[max(0, y - band) : y + band, x0 : x0 + L],
            weed[max(0, y - band) : y + band, x0 : x0 + L],
            specks[max(0, y - band) : y + band, x0 : x0 + L],
            [],
            px_cm,
            unsure[max(0, y - band) : y + band, x0 : x0 + L],
        )
        zo = np.vstack([z, zo])
        for k, s in enumerate(sorted(st["starts"])):
            cv2.putText(
                zo,
                str(k + 1),
                (s, zo.shape[0] // 2 + int(1.2 / px_cm)),
                0,
                max(0.5, 0.06 / px_cm),
                (0, 220, 255),
                max(1, int(0.02 / px_cm)),
            )
        rec["proba_50cm"] = {"smocuri": st["smocuri"], "figura": save(f"proba_{cid}.jpg", zo)}
    R["foto"].append(rec)
    print(cid, {k: v for k, v in rec.items() if k != "randuri_detaliu"})


# ---------------------------------------------------------------- ground-plane rectification
def rectify(img, f_px, pitch_deg, alt, x_half, y0, y1, res_cm):
    """Top-down view of the ground strip X in [-x_half, x_half], Y in [y0, y1] metres ahead."""
    h, w = img.shape[:2]
    cx, cy = w / 2, h / 2
    th = math.radians(pitch_deg)
    nx = int(2 * x_half * 100 / res_cm)
    ny = int((y1 - y0) * 100 / res_cm)
    X, Y = np.meshgrid(np.linspace(-x_half, x_half, nx), np.linspace(y1, y0, ny))
    zc = Y * math.cos(th) + alt * math.sin(th)  # along the optical axis
    yc = -Y * math.sin(th) + alt * math.cos(th)  # image down
    u = (cx + f_px * X / zc).astype(np.float32)
    v = (cy + f_px * yc / zc).astype(np.float32)
    return cv2.remap(img, u, v, cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT)


def srt(path):
    t = open(path, encoding="utf-8", errors="ignore").read()
    return {
        k: [float(x) for x in re.findall(k + r": ([\d.\-]+)", t)] for k in ("rel_alt", "gb_pitch")
    }


# ---------------------------------------------------------------- B. video 0020: microplot mosaic
vid = glob.glob(os.path.join(SRC, "DJI_*_0020_D.MP4"))[0]
S = srt(vid.replace(".MP4", ".SRT"))
RES = 0.3  # cm per mosaic pixel
XH, Y0, Y1 = 1.9, 1.6, 2.6
PITCH = -min(S["gb_pitch"])
cap = cv2.VideoCapture(vid)
n = int(cap.get(7))
STEP = 4
strips = []
for i in range(0, n, STEP):
    cap.set(1, i)
    ok, fr = cap.read()
    if not ok:
        break
    alt = S["rel_alt"][min(i, len(S["rel_alt"]) - 1)]
    strips.append(rectify(fr, F_VIDEO, PITCH, alt, XH, Y0, Y1, RES))

pos, resp_all = [(0.0, 0.0)], []
for a_, b_ in zip(strips, strips[1:]):
    ga = cv2.cvtColor(a_, cv2.COLOR_BGR2GRAY).astype(np.float32)
    gb = cv2.cvtColor(b_, cv2.COLOR_BGR2GRAY).astype(np.float32)
    (dx, dy), resp = cv2.phaseCorrelate(ga, gb, cv2.createHanningWindow(ga.shape[::-1], cv2.CV_32F))
    resp_all.append(resp)
    pos.append((pos[-1][0] - dx, pos[-1][1] - dy))
sh, sw = strips[0].shape[:2]
ymin, xmin = min(p[1] for p in pos), min(p[0] for p in pos)
MH = int(max(p[1] for p in pos) - ymin) + sh + 2
MW = int(max(p[0] for p in pos) - xmin) + sw + 2
# no blending: flying forward, each later strip overwrites, so every spot keeps its nearest view
mosaic = np.zeros((MH, MW, 3), np.uint8)
cov = np.zeros((MH, MW), bool)
for s, (px, py) in zip(strips, pos):
    oy, ox = int(round(py - ymin)), int(round(px - xmin))
    valid = s.sum(2) > 0
    mosaic[oy : oy + sh, ox : ox + sw][valid] = s[valid]
    cov[oy : oy + sh, ox : ox + sw] |= valid
cols = np.where(cov.mean(0) > 0.97)[0]
mosaic, cov = mosaic[:, cols[0] : cols[-1]], cov[:, cols[0] : cols[-1]]
rws = np.where(cov.all(1))[0]
mosaic = mosaic[rws[0] : rws[-1]]

# rows run along the flight (vertical): transpose so that rows are horizontal,
# then flip so that the flight start is on the left
it = np.ascontiguousarray(mosaic.transpose(1, 0, 2))[:, ::-1]
raw = green(it, THR_VIDEO)
# the drone drifted slowly across the rows, so rows cross the long mosaic at a small
# angle. A rotation would cut most of the width; a shear keeps every pixel.
best = None
pad = int(0.12 * it.shape[1])  # room for up to ~7 deg of drift
for t in np.arange(-0.12, 0.1201, 0.0025):
    Msh = np.float32([[1, 0, 0], [t, 1, pad]])
    size = (it.shape[1], it.shape[0] + 2 * pad)
    mm = cv2.warpAffine(raw, Msh, size, flags=cv2.INTER_NEAREST)
    vv = cv2.warpAffine(np.ones_like(raw), Msh, size, flags=cv2.INTER_NEAREST)
    prof = mm.sum(1) / np.maximum(vv.sum(1), 1)
    prof[vv.sum(1) < 0.3 * it.shape[1]] = 0
    sc = float(prof.var())
    if best is None or sc > best[0]:
        best = (sc, t, Msh, size)
_, SHEAR, Msh, size = best
raw = cv2.warpAffine(raw, Msh, size, flags=cv2.INTER_NEAREST)
valid = cv2.warpAffine(np.ones(it.shape[:2], np.uint8), Msh, size, flags=cv2.INTER_NEAREST) > 0
it = cv2.warpAffine(it, Msh, size)
keep = valid.sum(1) >= 0.3 * it.shape[1]  # rows of pixels seen on at least 30% of the length
r0, r1 = np.where(keep)[0][[0, -1]]
it, raw, valid = it[r0:r1], raw[r0:r1], valid[r0:r1]
m_all, _ = drop_specks(raw, RES)

# plots along the flight: cross alleys are >= 1 m stretches with almost no green
k = int(20 / RES)
along = np.convolve(m_all.sum(0) / np.maximum(valid.sum(0), 1), np.ones(k) / k, "same")
low = along < 0.2 * np.median(along)
alleys, start = [], None
for x, v in enumerate(low):
    if v and start is None:
        start = x
    if (not v or x == len(low) - 1) and start is not None:
        if (x - start) * RES >= 100:
            alleys.append((start, x))
        start = None
edges = [0] + [p for s, e in alleys for p in (s, e)] + [raw.shape[1]]
segments = [(edges[i], edges[i + 1]) for i in range(0, len(edges), 2)]
segments = [(s, e) for s, e in segments if (e - s) * RES >= 300]

f_ = it.astype(np.float32)
EXG = (2 * f_[..., 1] - f_[..., 2] - f_[..., 0]) / (f_.sum(2) + 1e-6)

# each ~10 m stretch on its own: the remaining drift is fitted again, rows found again
ov_all = it.copy()
ov_all[~valid] = (30, 30, 30)
segs = []
for si, (sa, sb) in enumerate(segments):
    name = chr(65 + si)
    sub = [x[:, sa:sb] for x in (raw, valid.astype(np.uint8), it, EXG)]
    best = None
    for t in np.arange(-0.03, 0.0301, 0.001):
        Mt = np.float32([[1, 0, 0], [t, 1, 0]])
        size = (sub[0].shape[1], sub[0].shape[0])
        mm = cv2.warpAffine(sub[0], Mt, size, flags=cv2.INTER_NEAREST)
        vv = cv2.warpAffine(sub[1], Mt, size, flags=cv2.INTER_NEAREST)
        pr = mm.sum(1) / np.maximum(vv.sum(1), 1)
        pr[vv.mean(1) < 0.9] = 0
        if best is None or pr.var() > best[0]:
            best = (pr.var(), Mt, size)
    _, Mt, size = best
    rs_, vs_, is_, es_ = (
        cv2.warpAffine(sub[0], Mt, size, flags=cv2.INTER_NEAREST),
        cv2.warpAffine(sub[1], Mt, size, flags=cv2.INTER_NEAREST) > 0,
        cv2.warpAffine(sub[2], Mt, size),
        cv2.warpAffine(sub[3], Mt, size),
    )
    full = np.where(vs_.mean(1) >= 0.9)[0]  # lines of pixels seen along the whole stretch
    r0, r1 = full[0], full[-1]
    rs_, vs_, is_, es_ = rs_[r0:r1], vs_[r0:r1], is_[r0:r1], es_[r0:r1]
    m, specks = drop_specks(rs_, RES)
    pr = m.sum(1) / np.maximum(vs_.sum(1), 1)
    kk = max(3, int(2 / RES))
    pr = np.convolve(pr, np.ones(kk) / kk, "same")
    ys = peaks(pr, int(8 / RES), 0.2)
    crop, weed, unsure = split(m, ys, RES)
    half = int(3 / RES)
    rows = []
    for y in ys:
        st = row_stats(crop, y, RES, 0, None, vs_)
        band = slice(max(0, y - half), y + half + 1)
        rows.append(
            {
                "y_cm": round(y * RES, 1),
                "verde_pe_rand_pct": round(100 * float(m[band][vs_[band]].mean()), 2),
                "exg_mediu": round(float(es_[band][vs_[band]].mean()), 4),
                "continuitate_pct": st["continuitate_pct"] if st else None,
            }
        )
    between = np.ones_like(m, bool)
    for y in ys:
        between[max(0, y - int(4 / RES)) : y + int(4 / RES) + 1] = False
    groups, cur = [], [0]
    for j in range(1, len(ys)):
        if (ys[j] - ys[j - 1]) * RES > 25:
            groups.append(cur)
            cur = []
        cur.append(j)
    if ys:
        groups.append(cur)
    blocks = []
    for g in groups:
        ylo = max(0, ys[g[0]] - int(7 / RES))
        yhi = min(m.shape[0], ys[g[-1]] + int(7 / RES))
        at_edge = ys[g[0]] * RES < 25 or (m.shape[0] - ys[g[-1]]) * RES < 25
        v_ = vs_[ylo:yhi]
        blocks.append(
            {
                "bloc": f"{name}{len(blocks) + 1}",
                "randuri": len(g),
                "latime_cm": int((yhi - ylo) * RES),
                "la_marginea_imaginii": bool(at_edge),
                "verde_pct": round(100 * float(m[ylo:yhi][v_].mean()), 2),
                "verde_intre_randuri_pct": round(
                    100 * float(m[ylo:yhi][v_ & between[ylo:yhi]].mean()), 2
                ),
                "exg_mediu": round(float(es_[ylo:yhi][v_].mean()), 4),
            }
        )
        cv2.rectangle(is_, (2, ylo), (is_.shape[1] - 3, yhi), (255, 255, 255), 4)
        cv2.putText(is_, blocks[-1]["bloc"], (30, ylo + 60), 0, 2, (255, 255, 255), 5)
    ov = overlay(is_, crop, weed, specks, ys, RES, unsure)
    ov[~vs_] = (30, 30, 30)
    x0 = int(100 / RES)
    segs.append(
        {
            "segment": name,
            "de_la_m": round(sa * RES / 100, 1),
            "pana_la_m": round(sb * RES / 100, 1),
            "latime_vazuta_m": round((r1 - r0) * RES / 100, 2),
            "randuri": len(ys),
            "distante_cm": [round((b - a_) * RES, 1) for a_, b in zip(ys, ys[1:])],
            "grupuri_randuri": [len(g) for g in groups],
            "verde_total_pct": round(100 * float(m[vs_].mean()), 2),
            "verde_intre_randuri_pct": round(100 * float(m[between & vs_].mean()), 2),
            "blocuri": blocks,
            "randuri_detaliu": rows,
            "figura": save(f"video_0020_{name}.jpg", ov, 2400),
            "figura_detaliu": save(
                f"video_0020_{name}_detaliu.jpg",
                np.hstack([is_[:, x0 : x0 + int(150 / RES)], ov[:, x0 : x0 + int(150 / RES)]]),
                1600,
            ),
        }
    )
    cv2.putText(ov_all, name, (sa + 40, 160), 0, 5, (255, 255, 255), 12)
for s_, e_ in alleys:
    cv2.rectangle(ov_all, (s_, 0), (e_, ov_all.shape[0] - 1), (0, 140, 255), 10)

R["video"] = {
    "fisier": os.path.basename(vid),
    "pitch_grade": PITCH,
    "deriva_cm_pe_m": round(abs(SHEAR) * 100, 1),
    "alt_m": round(float(np.median(S["rel_alt"])), 2),
    "fasie_m": [Y0, Y1],
    "lungime_m": round(it.shape[1] * RES / 100, 1),
    "cm_pe_pixel": RES,
    "potrivire_cadre_mediana": round(float(np.median(resp_all)), 3),
    "alei_m": [[round(s_ * RES / 100, 1), round(e_ * RES / 100, 1)] for s_, e_ in alleys],
    "segmente": segs,
    "figura": save("video_0020_mozaic.jpg", ov_all, 2400),
}
for sg in segs:
    print({k: v for k, v in sg.items() if k != "randuri_detaliu"})
    print("  ", sg["blocuri"])
print("alleys", R["video"]["alei_m"])

# ---------------------------------------------------------------- C. oblique photos
R["oblice"] = []
for cid in ["0014", "0015", "0016", "0017"]:
    f = glob.glob(os.path.join(SRC, f"DJI_*_{cid}_D.JPG"))[0]
    md = meta(f)
    alt = float(md["RelativeAltitude"])
    pitch = -float(md["GimbalPitchDegree"])
    lo = alt / math.tan(math.radians(pitch + 28)) + 0.05
    strip = rectify(cv2.imread(f), F_FOTO, pitch, alt, 0.8, lo, lo + 0.8, 0.1)
    raw = green(strip, THR_FOTO)
    # rows may run away from the camera or across it: keep the orientation that fits better
    cand = []
    for t in (False, True):
        mm = np.ascontiguousarray(raw.T) if t else raw
        ii = np.ascontiguousarray(strip.transpose(1, 0, 2)) if t else strip
        a, v = row_angle(mm)
        cand.append((v, t, ii, mm, a))
    _, t, ii, mm, a = max(cand, key=lambda c: c[0])
    ii, mm = level(ii, mm, a)
    m, specks = drop_specks(mm, 0.1)
    ys = find_rows(m, 0.1)
    crop, weed, unsure = split(m, ys, 0.1)
    rows = [row_stats(crop, y, 0.1) for y in ys]
    rec = {
        "id": cid,
        "alt_m": round(alt, 2),
        "pitch_grade": round(pitch, 1),
        "randuri_spre_camera": t,
        "fasie_m": [round(lo, 2), round(lo + 0.8, 2)],
        "mm_pe_pixel_departe": round((lo + 0.8) / math.cos(math.radians(pitch)) / F_FOTO * 1e3, 2),
        "randuri": len(ys),
        "distante_cm": [round((b - a_) * 0.1, 1) for a_, b in zip(ys, ys[1:])],
        "cultura_pct": pct(crop),
        "buruieni_pct": pct(weed),
        "nesigur_pct": pct(unsure),
        "pete_mici_pct": pct(specks),
        "smocuri_pe_m": round(
            sum(r["smocuri"] for r in rows) / max(0.01, sum(r["lungime_m"] for r in rows)), 1
        ),
        "figura": save(f"oblic_{cid}.jpg", overlay(ii, crop, weed, specks, ys, 0.1, unsure), 900),
    }
    R["oblice"].append(rec)
    print(cid, rec)

json.dump(R, open(os.path.join(OUT, "microparcele.json"), "w", encoding="utf-8"), indent=1)
