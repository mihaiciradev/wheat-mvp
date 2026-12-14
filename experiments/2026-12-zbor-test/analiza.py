"""FENIA - analiza programatica a setului Drona_Footage_Decembrie2026 (toate capturile).

Ruleaza:  py -3 -P analiza.py <folder_footage> <folder_iesire>
Produce:  <iesire>/rezultate.json  +  <iesire>/figuri/*.jpg
Fara AI: metadate, calibrare radiometrica, indici spectrali si prelucrare clasica de imagine.
"""

import collections
import glob
import json
import math
import os
import re
import statistics
import sys

import cv2
import numpy as np

SRC, OUT = sys.argv[1], sys.argv[2]
FIG = os.path.join(OUT, "figuri")
os.makedirs(FIG, exist_ok=True)
for old in glob.glob(os.path.join(FIG, "*.jpg")):
    os.remove(old)
R = {}

F_RGB, F_MS = 3725.15, 2170.0  # focala calibrata in pixeli (din XMP)
W_RGB, H_RGB, W_MS, H_MS = 5280, 3956, 2592, 1944
HALF_VFOV_FOTO = math.degrees(math.atan((H_RGB / 2) / F_RGB))  # ~28 grade
F_VIDEO = 960 / math.tan(math.radians(36.87))  # 24 mm echivalent, 1920 px
HALF_VFOV_VIDEO = math.degrees(math.atan(540 / F_VIDEO))  # ~22.9 grade


def meta(path):
    data = open(path, "rb").read(3_000_000)
    return {k.decode(): v.decode() for k, v in re.findall(rb'drone-dji:(\w+)="([^"]*)"', data)}


def save(name, img, width=1400, q=82):
    h, w = img.shape[:2]
    if w > width:
        img = cv2.resize(img, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(FIG, name), img, [cv2.IMWRITE_JPEG_QUALITY, q])
    return name


def label(img, text, scale=None):
    img = img.copy()
    s = scale or max(1.0, img.shape[1] / 1400)
    cv2.rectangle(img, (0, 0), (int(len(text) * 15 * s) + 20, int(42 * s)), (0, 0, 0), -1)
    cv2.putText(
        img,
        text,
        (10, int(30 * s)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.9 * s,
        (255, 255, 255),
        max(1, int(2 * s)),
        cv2.LINE_AA,
    )
    return img


def exg_of(bgr):
    f = bgr.astype(np.float32)
    b, g, r = cv2.split(f)
    s = b + g + r + 1e-6
    return 2 * g / s - r / s - b / s


def exg_mask(exg, thr=None):
    u8 = np.clip((exg + 0.1) / 0.5 * 255, 0, 255).astype(np.uint8)
    if thr is None:
        t, m = cv2.threshold(u8, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
        thr = t / 255 * 0.5 - 0.1
    else:
        m = ((exg > thr) * 255).astype(np.uint8)
    return cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8)), float(thr)


# ---------------------------------------------------------------- 1. inventar
files = sorted(os.listdir(SRC))
R["inventar"] = [
    {"fisier": f, "mb": round(os.path.getsize(os.path.join(SRC, f)) / 1e6, 2)} for f in files
]
R["total_gb"] = round(sum(i["mb"] for i in R["inventar"]) / 1000, 2)
caps = {}
for f in files:
    m = re.match(r"DJI_(\d{14})_(\d{4})_(.+)\.(\w+)$", f)
    if m:
        c = caps.setdefault(m.group(2), {"ora": m.group(1), "parti": []})
        c["parti"].append(m.group(3) + "." + m.group(4).upper())
need_photo = {"D.JPG", "MS_G.TIF", "MS_R.TIF", "MS_RE.TIF", "MS_NIR.TIF"}
for k, c in caps.items():
    parts = set(c["parti"])
    if any(x.endswith("MP4") or x.endswith("SRT") for x in parts):
        c["tip"] = "video"
        c["lipsa"] = [x for x in ["D.MP4", "D.SRT", "F.MP4", "F.SRT"] if x not in parts]
    else:
        c["tip"] = "foto"
        c["lipsa"] = sorted(need_photo - parts)
R["capturi"] = caps


def stem_of(cid):
    for f in files:
        if f.endswith("_D.JPG") and f[19:23] == cid:
            return f[:-6]
    return None


# ---------------------------------------------------------------- 2. metadate foto
photos = []
for f in sorted(glob.glob(os.path.join(SRC, "*_D.JPG"))):
    m = meta(f)
    alt, pitch = float(m["RelativeAltitude"]), float(m["GimbalPitchDegree"])
    vertical = abs(pitch) > 80
    dist = (
        alt
        if vertical
        else (alt / math.sin(math.radians(abs(pitch))) if abs(pitch) > 1 else float("inf"))
    )
    photos.append(
        {
            "id": os.path.basename(f)[19:23],
            "alt": alt,
            "pitch": pitch,
            "yaw": float(m["GimbalYawDegree"]),
            "lat": float(m["GpsLatitude"]),
            "lon": float(m["GpsLongitude"]),
            "rtk_flag": int(m.get("RtkFlag", 0)),
            "rtk_std": [float(m.get(k, "nan")) for k in ("RtkStdLat", "RtkStdLon", "RtkStdHgt")],
            "vertical": vertical,
            "dist_centru_m": round(dist, 2) if dist != float("inf") else None,
            "pixel_centru_mm": round(dist / F_RGB * 1000, 2) if dist != float("inf") else None,
            "orizont_vizibil": (not vertical) and abs(pitch) < HALF_VFOV_FOTO,
        }
    )
R["foto"] = photos
R["half_vfov"] = {"foto": round(HALF_VFOV_FOTO, 1), "video": round(HALF_VFOV_VIDEO, 1)}
P = {p["id"]: p for p in photos}

# contact sheet cu toate capturile foto
tiles = []
for p in photos:
    im = cv2.imread(os.path.join(SRC, stem_of(p["id"]) + "_D.JPG"))
    t = cv2.resize(im, (480, 360), interpolation=cv2.INTER_AREA)
    tag = f"{p['id']}  {p['alt']:.1f} m  {'drept in jos' if p['vertical'] else ('%d grade' % round(abs(p['pitch'])))}"
    tiles.append(label(t, tag, 0.55))
while len(tiles) % 4:
    tiles.append(np.full((360, 480, 3), 240, np.uint8))
rows = [np.hstack(tiles[i : i + 4]) for i in range(0, len(tiles), 4)]
save("toate_capturile.jpg", np.vstack(rows), 1920)


# ---------------------------------------------------------------- 3. video (SRT) + verificarea unghiului din imagine
def parse_srt(path):
    t = open(path, encoding="utf-8", errors="ignore").read()
    g = lambda k: [float(x) for x in re.findall(k + r": ([\d.\-]+)", t)]
    return {
        "lat": g("latitude"),
        "lon": g("longitude"),
        "alt": g("rel_alt"),
        "pitch": g("gb_pitch"),
    }


def vanishing_pitch(path):
    cap = cv2.VideoCapture(path)
    n = int(cap.get(7))
    res = []
    for frac in np.linspace(0.02, 0.98, 12):
        cap.set(1, int(n * frac))
        ok, im = cap.read()
        if not ok:
            continue
        m = ((exg_of(im) > 0.06) * 255).astype(np.uint8)
        m = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 15)))
        L = cv2.HoughLinesP(m, 1, np.pi / 360, 120, minLineLength=250, maxLineGap=40)
        if L is None:
            continue
        L = L.reshape(-1, 4).astype(float)
        ang = np.degrees(np.arctan2(L[:, 3] - L[:, 1], L[:, 2] - L[:, 0])) % 180
        L = L[(ang > 35) & (ang < 145)]
        if len(L) < 20:
            continue
        A = np.stack([L[:, 3] - L[:, 1], L[:, 0] - L[:, 2]], 1)
        A /= np.linalg.norm(A, axis=1, keepdims=True)
        c = A[:, 0] * L[:, 0] + A[:, 1] * L[:, 1]
        best = None
        rng = np.random.default_rng(0)
        for _ in range(400):
            i, j = rng.choice(len(L), 2, replace=False)
            M = A[[i, j]]
            if abs(np.linalg.det(M)) < 1e-3:
                continue
            pt = np.linalg.solve(M, c[[i, j]])
            inl = np.abs(A @ pt - c) < 6
            if best is None or inl.sum() > best.sum():
                best = inl
        pt = np.linalg.lstsq(A[best], c[best], rcond=None)[0]
        if pt[1] < 540:  # punctul de fuga trebuie sa fie deasupra centrului
            res.append(math.degrees(math.atan((540 - pt[1]) / F_VIDEO)))
    return res


lat0, lon0 = 45.96115, 20.75733
kx, ky = 111320 * math.cos(math.radians(lat0)), 111320
videos = []
for s in sorted(glob.glob(os.path.join(SRC, "*_D.SRT"))):
    d = parse_srt(s)
    n = len(d["alt"])
    step = max(1, n // 120)
    x = [(lo - lon0) * kx for lo in d["lon"]]
    y = [(la - lat0) * ky for la in d["lat"]]
    vid = os.path.basename(s).replace(".SRT", ".MP4")
    pitch = d["pitch"][0]
    v = {
        "fisier": vid,
        "id": vid[19:23],
        "cadre": n,
        "durata_s": round(n / 29.97, 1),
        "alt_min": min(d["alt"]),
        "alt_max": max(d["alt"]),
        "pitch": pitch,
        "distanta_m": round(
            sum(math.hypot(x[i + 1] - x[i], y[i + 1] - y[i]) for i in range(n - 1)), 1
        ),
        "x": [round(a, 2) for a in x[::step]],
        "y": [round(a, 2) for a in y[::step]],
        "orizont_vizibil": abs(pitch) < HALF_VFOV_VIDEO,
        "unghi_sus": round(abs(pitch) - HALF_VFOV_VIDEO, 1),
        "unghi_jos": round(abs(pitch) + HALF_VFOV_VIDEO, 1),
    }
    if n > 100 and abs(pitch) > 20:
        vp = vanishing_pitch(os.path.join(SRC, vid))
        if vp:
            v["unghi_din_imagine"] = round(statistics.median(vp), 1)
            v["cadre_verificate"] = len(vp)
    videos.append(v)
R["video"] = videos
R["foto_xy"] = [
    {"id": p["id"], "x": round((p["lon"] - lon0) * kx, 2), "y": round((p["lat"] - lat0) * ky, 2)}
    for p in photos
]

vid_res = []
for v in videos:
    if v["cadre"] < 100:
        continue
    cap = cv2.VideoCapture(os.path.join(SRC, v["fisier"]))
    n = int(cap.get(7))
    H = int(cap.get(4))
    ts, cov, thumbs = [], [], []
    for i in range(0, n, 30):
        cap.set(1, i)
        ok, fr = cap.read()
        if not ok:
            break
        cov.append(round(float((exg_of(fr)[int(H * 0.55) : int(H * 0.95)] > 0.08).mean() * 100), 2))
        ts.append(round(i / 29.97, 1))
    for frac in (0.05, 0.35, 0.65, 0.95):
        cap.set(1, int(n * frac))
        ok, fr = cap.read()
        if ok:
            thumbs.append(cv2.resize(fr, (480, 270)))
    save(f"video_{v['id']}.jpg", np.hstack(thumbs), 1920)
    vid_res.append(
        {
            "fisier": v["fisier"],
            "id": v["id"],
            "t": ts,
            "acoperire": cov,
            "min": min(cov),
            "max": max(cov),
        }
    )
R["video_transect"] = vid_res

# ---------------------------------------------------------------- 4. PPK / RTK
mrk = open(glob.glob(os.path.join(SRC, "*.MRK"))[0]).read().strip().splitlines()
q = [int(re.search(r"(\d+),Q", l).group(1)) for l in mrk if ",Q" in l]
mrk_ids = [int(l.split()[0]) for l in mrk]
raw = open(glob.glob(os.path.join(SRC, "*PPKRAW.bin"))[0], "rb").read()


def crc24q(b):
    crc = 0
    for x in b:
        crc ^= x << 16
        for _ in range(8):
            crc <<= 1
            if crc & 0x1000000:
                crc ^= 0x1864CFB
    return crc & 0xFFFFFF


types = collections.Counter()
i = 0
while i < len(raw) - 6:
    if raw[i] == 0xD3 and (raw[i + 1] & 0xFC) == 0:
        ln = ((raw[i + 1] & 3) << 8) | raw[i + 2]
        if i + 6 + ln <= len(raw) and crc24q(raw[i : i + 3 + ln]) == int.from_bytes(
            raw[i + 3 + ln : i + 6 + ln], "big"
        ):
            types[(raw[i + 3] << 4) | (raw[i + 4] >> 4)] += 1
            i += 6 + ln
            continue
    i += 1
obs = open(glob.glob(os.path.join(SRC, "*PPKOBS.obs"))[0], errors="ignore").read()
hdr, body = obs.split("END OF HEADER", 1)
ep = re.findall(r"^> (\d{4}\s+\d+\s+\d+\s+\d+\s+\d+\s+[\d.]+)\s+(\d)\s+(\d+)", body, re.M)
ns = [int(e[2]) for e in ep]
secs = [float(e[0].split()[-1]) + 60 * int(e[0].split()[-2]) for e in ep[:200]]
snr = collections.defaultdict(list)
for l in body.splitlines():
    if l[:1] in "GREC" and l[1:3].strip().isdigit():
        f = l[3 + 48 : 3 + 64][:14].strip()
        if f:
            snr[l[0]].append(float(f))
MSG = {
    1005: "poziția unei stații de bază",
    1006: "poziția unei stații de bază",
    1033: "descrierea stației de bază",
}
R["ppk"] = {
    "declansari_mrk": len(q),
    "mrk_poze": [f"{x:04d}" for x in mrk_ids],
    "rtk_fix": q.count(50),
    "rtk_float": q.count(34),
    "single": q.count(16),
    "fara_solutie": q.count(0),
    "fara_solutie_poze": [f"{mrk_ids[k]:04d}" for k, v in enumerate(q) if v == 0],
    "rtcm_tipuri": {str(k): v for k, v in sorted(types.items())},
    "rtcm_total": sum(types.values()),
    "mesaje_statie_baza": sum(types[k] for k in MSG),
    "epoci": len(ep),
    "start": " ".join(ep[0][0].split()[:5]),
    "stop": " ".join(ep[-1][0].split()[:5]),
    "interval_s": round(statistics.median([b - a for a, b in zip(secs, secs[1:])]), 2),
    "sateliti_median": statistics.median(ns),
    "sateliti_min": min(ns),
    "sateliti_max": max(ns),
    "snr_median": {k: round(statistics.median(v), 1) for k, v in snr.items()},
}


# ---------------------------------------------------------------- 5. multispectral: calibrare, aliniere, indici
def band(stem, b):
    p = os.path.join(SRC, f"{stem}_MS_{b}.TIF")
    if not os.path.exists(p):  # la 0012 MS are alt timestamp
        alt = glob.glob(os.path.join(SRC, f"DJI_*_{stem[-4:]}_MS_{b}.TIF"))
        p = alt[0]
    m = meta(p)
    a = cv2.imread(p, cv2.IMREAD_UNCHANGED).astype(np.float32)
    bl, g, e = float(m["BlackLevel"]), float(m["SensorGain"]), float(m["ExposureTime"]) * 1e-6
    cx, cy = float(m["CalibratedOpticalCenterX"]), float(m["CalibratedOpticalCenterY"])
    k = [float(x) for x in m["VignettingData"].split(",")]
    yy, xx = np.indices(a.shape)
    r = np.hypot(xx - cx, yy - cy)
    vig = 1 + sum(k[i] * r ** (i + 1) for i in range(6))
    refl = (
        (a - bl) / 65535 * vig / (g * e) * float(m["SensorGainAdjustment"]) / float(m["Irradiance"])
    )
    H = np.array([float(x) for x in m["CalibratedHMatrix"].split(",")]).reshape(3, 3)
    return cv2.warpPerspective(refl.astype(np.float32), H, (a.shape[1], a.shape[0])), m


def ecc_align(ref, mov):
    r8 = cv2.normalize(cv2.GaussianBlur(ref, (0, 0), 1.5), None, 0, 1, cv2.NORM_MINMAX)
    m8 = cv2.normalize(cv2.GaussianBlur(mov, (0, 0), 1.5), None, 0, 1, cv2.NORM_MINMAX)
    warp = np.eye(2, 3, dtype=np.float32)
    try:
        _, warp = cv2.findTransformECC(
            r8,
            m8,
            warp,
            cv2.MOTION_AFFINE,
            (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 200, 1e-6),
            None,
            5,
        )
        return cv2.warpAffine(
            mov, warp, (ref.shape[1], ref.shape[0]), flags=cv2.INTER_LINEAR + cv2.WARP_INVERSE_MAP
        ), warp
    except cv2.error:
        return mov, None


def colorize(idx, lo, hi):
    return cv2.applyColorMap(
        np.clip((idx - lo) / (hi - lo) * 255, 0, 255).astype(np.uint8), cv2.COLORMAP_VIRIDIS
    )


def roi_slices(h, w, vertical):
    if vertical:
        return (slice(int(h * 0.15), int(h * 0.85)), slice(int(w * 0.15), int(w * 0.85)))
    return (slice(int(h * 0.55), int(h * 0.95)), slice(int(w * 0.10), int(w * 0.90)))


def fc_img(G, Rr, N, roi):
    def n8(x):
        lo, hi = np.percentile(x[roi], (1, 99))
        return np.clip((x - lo) / (hi - lo + 1e-9) * 255, 0, 255).astype(np.uint8)

    return cv2.merge([n8(G), n8(Rr), n8(N)])


analyzed = [p for p in photos if p["alt"] > 0.3 and not caps[p["id"]]["lipsa"]]
R["excluse"] = [
    {"id": p["id"], "motiv": "făcută de pe sol, cu camera orizontală"}
    for p in photos
    if p["alt"] <= 0.3
]
ms_res = []
for p in analyzed:
    sid, stem = p["id"], stem_of(p["id"])
    Rb, mR = band(stem, "R")
    N, mN = band(stem, "NIR")
    RE, mRE = band(stem, "RE")
    G, mG = band(stem, "G")
    h, w = Rb.shape
    roi = roi_slices(h, w, p["vertical"])

    def edge_corr(a, b):
        ga = cv2.magnitude(cv2.Sobel(a, cv2.CV_32F, 1, 0), cv2.Sobel(a, cv2.CV_32F, 0, 1))[roi]
        gb = cv2.magnitude(cv2.Sobel(b, cv2.CV_32F, 1, 0), cv2.Sobel(b, cv2.CV_32F, 0, 1))[roi]
        return float(np.corrcoef(ga.ravel(), gb.ravel())[0, 1])

    cb = edge_corr(N, Rb)
    R2, warp = ecc_align(N, Rb)
    ca = edge_corr(N, R2)
    ok = warp is not None and ca > cb
    if not ok:
        R2 = Rb
    RE2, w2 = ecc_align(N, RE)
    RE2 = RE2 if w2 is not None else RE
    G2, w3 = ecc_align(N, G)
    G2 = G2 if w3 is not None else G
    ndvi = (N - R2) / (N + R2 + 1e-9)
    ndre = (N - RE2) / (N + RE2 + 1e-9)
    gndvi = (N - G2) / (N + G2 + 1e-9)
    nv = ndvi[roi]
    nvc = np.clip(nv, -0.2, 1.0)
    t, _ = cv2.threshold(
        ((nvc + 0.2) / 1.2 * 255).astype(np.uint8), 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU
    )
    otsu = t / 255 * 1.2 - 0.2
    hist, edges = np.histogram(nvc, bins=60, range=(-0.2, 1.0))
    mad = float(np.median(np.abs(nv - np.median(nv)))) * 1.4826
    robust = float(np.median(nv) + 3 * mad)
    ms_res.append(
        {
            "id": sid,
            "alt": p["alt"],
            "pitch": p["pitch"],
            "vertical": p["vertical"],
            "irr": {
                "G": float(mG["Irradiance"]),
                "R": float(mR["Irradiance"]),
                "RE": float(mRE["Irradiance"]),
                "NIR": float(mN["Irradiance"]),
            },
            "corelatie_inainte": round(cb, 3),
            "corelatie_dupa": round(ca, 3),
            "ecc_acceptat": bool(ok),
            "ndvi_median": round(float(np.median(nv)), 3),
            "ndvi_medie": round(float(nv.mean()), 3),
            "ndvi_p95": round(float(np.percentile(nv, 95)), 3),
            "ndvi_mod_sol": round(float(edges[np.argmax(hist)] + 0.01), 3),
            "prag_otsu": round(float(otsu), 3),
            "prag_robust": round(robust, 3),
            "acoperire_ndvi_otsu_pct": round(float((nv > otsu).mean() * 100), 1),
            "acoperire_ndvi_robust_pct": round(float((nv > robust).mean() * 100), 1),
            "ndre_median": round(float(np.median(ndre[roi])), 3),
            "gndvi_median": round(float(np.median(gndvi[roi])), 3),
            "hist": hist.tolist(),
            "hist_edges": [round(float(e), 3) for e in edges],
        }
    )
    if sid in ("0016", "0005", "0010", "0013"):
        vis = colorize(ndvi, 0.1, 0.7)
        vis[ndvi == 0] = 0
        save(f"ndvi_{sid}.jpg", label(vis, f"NDVI {sid} (0.1 - 0.7)"))
        save(f"ndre_{sid}.jpg", label(colorize(ndre, 0.0, 0.35), f"NDRE {sid} (0.0 - 0.35)"))
    if sid in ("0016", "0010", "0005"):
        a, b = fc_img(G, Rb, N, roi), fc_img(G2, R2, N, roi)
        if sid == "0016":
            nn = cv2.GaussianBlur(N, (0, 0), 15).copy()
            nn[: h // 2] = 0
            _, _, _, (mx, my) = cv2.minMaxLoc(nn)
        else:
            mx, my = w // 2, h // 2
        x0, y0 = max(0, mx - 220), max(0, my - 220)
        crop = lambda im: cv2.resize(
            im[y0 : y0 + 440, x0 : x0 + 440], (520, 520), interpolation=cv2.INTER_NEAREST
        )
        save(
            f"aliniere_{sid}.jpg",
            np.hstack(
                [
                    label(crop(a), "Doar corectia din fabrica", 0.7),
                    np.zeros((520, 12, 3), np.uint8),
                    label(crop(b), "Dupa corectia automata", 0.7),
                ]
            ),
            1100,
        )
R["multispectral"] = ms_res


# ---------------------------------------------------------------- 6. RGB: plante (ExG), randuri, distanta intre randuri
def rows_fft(mask, gsd_mm):
    """Gaseste orientarea si distanta dintre randuri din periodicitatea mastii (FFT 2D)."""
    m = (
        cv2.resize(mask, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA).astype(np.float32)
        / 255
    )
    m -= m.mean()
    win = np.outer(np.hanning(m.shape[0]), np.hanning(m.shape[1])).astype(np.float32)
    F = np.fft.fftshift(np.fft.fft2(m * win))
    mag = np.abs(F)
    cy, cx = np.array(mag.shape) // 2
    yy, xx = np.indices(mag.shape)
    fr = np.hypot(
        (yy - cy) / mag.shape[0], (xx - cx) / mag.shape[1]
    )  # cicluri / pixel (la jumatate de rezolutie)
    period_px_min, period_px_max = 40 / gsd_mm / 2, 400 / gsd_mm / 2  # randuri intre 4 si 40 cm
    sel = (fr > 1 / period_px_max) & (fr < 1 / period_px_min)
    if not sel.any():
        return None
    k = np.argmax(np.where(sel, mag, 0))
    py, px = divmod(k, mag.shape[1])
    fy, fx = (py - cy) / mag.shape[0], (px - cx) / mag.shape[1]
    f = math.hypot(fy, fx)
    period_full = (1 / f) * 2
    snr = float(mag[py, px] / (np.median(mag[sel]) + 1e-9))
    phase = float(
        np.angle(np.fft.fft2(m * win)[(py - cy) % mag.shape[0], (px - cx) % mag.shape[1]])
    )
    return {
        "perioada_px": period_full,
        "distanta_cm": period_full * gsd_mm / 10,
        "fy": fy / 2,
        "fx": fx / 2,
        "faza": phase,
        "claritate": round(snr, 1),
        "unghi_grade": round(math.degrees(math.atan2(fy, fx)) % 180, 1),
    }


rgb_res = []
for p in analyzed:
    sid, stem = p["id"], stem_of(p["id"])
    im = cv2.imread(os.path.join(SRC, stem + "_D.JPG"))
    h, w = im.shape[:2]
    roi = roi_slices(h, w, p["vertical"])
    exg = exg_of(im)
    m, thr = exg_mask(exg[roi])
    cover = float((m > 0).mean() * 100)
    res = {
        "id": sid,
        "alt": p["alt"],
        "vertical": p["vertical"],
        "acoperire_exg_pct": round(cover, 1),
        "prag_exg": round(thr, 3),
    }
    over = im.copy()
    sub = over[roi]
    sub[m > 0] = (0, 255, 255)
    over[roi] = sub
    cv2.rectangle(
        over, (roi[1].start, roi[0].start), (roi[1].stop, roi[0].stop), (255, 255, 255), 6
    )
    if p["vertical"]:
        gsd = p["alt"] / F_RGB * 1000  # mm / pixel
        res["pixel_mm"] = round(gsd, 2)
        rf = rows_fft(m, gsd)
        if rf:
            res.update(
                {
                    k: (round(v, 2) if isinstance(v, float) else v)
                    for k, v in rf.items()
                    if k in ("distanta_cm", "claritate", "unghi_grade", "perioada_px")
                }
            )
            # desenam randurile din frecventa si faza gasite
            if sid in ("0005", "0010", "0013"):
                ri = im.copy()
                fy, fx, ph = rf["fy"], rf["fx"], rf["faza"]
                ys, xs = roi[0].start, roi[1].start
                nrm = math.hypot(fx, fy)
                dx, dy = -fy / nrm, fx / nrm  # directia randului
                for kk in range(-60, 60):
                    # maximele lui cos(2*pi*f.x + faza): f.x = k - faza/(2*pi)
                    x0, y0 = (
                        fx * (kk - ph / (2 * math.pi)) / (nrm**2),
                        fy * (kk - ph / (2 * math.pi)) / (nrm**2),
                    )
                    X0, Y0 = xs + x0, ys + y0
                    p1 = (int(X0 - dx * 6000), int(Y0 - dy * 6000))
                    p2 = (int(X0 + dx * 6000), int(Y0 + dy * 6000))
                    cv2.line(ri, p1, p2, (255, 80, 0), 14, cv2.LINE_AA)
                save(
                    f"randuri_vertical_{sid}.jpg",
                    label(ri, f"{sid}: randuri la {rf['distanta_cm']:.1f} cm (albastru)"),
                    1400,
                )
    else:
        md = cv2.dilate(m, cv2.getStructuringElement(cv2.MORPH_RECT, (3, 25)))
        L = cv2.HoughLinesP(
            md, 1, np.pi / 360, threshold=250, minLineLength=int(md.shape[0] * 0.45), maxLineGap=60
        )
        kept = []
        if L is not None:
            for x1, y1, x2, y2 in L.reshape(-1, 4).tolist():
                ang = math.degrees(math.atan2(y2 - y1, x2 - x1)) % 180
                if 20 < ang < 160:
                    xb = x1 + (x2 - x1) * ((md.shape[0] - y1) / (y2 - y1 + 1e-9))
                    kept.append(
                        (
                            xb,
                            ang,
                            (
                                x1 + roi[1].start,
                                y1 + roi[0].start,
                                x2 + roi[1].start,
                                y2 + roi[0].start,
                            ),
                        )
                    )
        kept.sort()
        groups = []
        for xb, ang, seg in kept:
            if groups and abs(xb - groups[-1][-1][0]) < 60 and abs(ang - groups[-1][-1][1]) < 6:
                groups[-1].append((xb, ang, seg))
            else:
                groups.append([(xb, ang, seg)])
        res["randuri_detectate"] = len(groups)
        if sid in ("0015", "0017"):
            ri = im.copy()
            for gp in groups:
                x1, y1, x2, y2 = gp[len(gp) // 2][2]
                cv2.line(ri, (x1, y1), (x2, y2), (255, 80, 0), 14, cv2.LINE_AA)
            save(
                f"randuri_{sid}.jpg",
                label(ri, f"{sid}: {len(groups)} randuri detectate (albastru)"),
                1400,
            )
    if sid in ("0017", "0010"):
        save(
            f"exg_masca_{sid}.jpg",
            label(over, f"{sid}: plante detectate (galben), zona analizata (alb)"),
            1400,
        )
        cy0, cx0 = (
            (int(h * 0.70), int(w * 0.40)) if not p["vertical"] else (int(h * 0.40), int(w * 0.40))
        )
        save(
            f"exg_detaliu_{sid}.jpg",
            np.hstack(
                [
                    label(im[cy0 : cy0 + 700, cx0 : cx0 + 1000], "Original"),
                    np.full((700, 14, 3), 255, np.uint8),
                    label(over[cy0 : cy0 + 700, cx0 : cx0 + 1000], "Plante detectate"),
                ]
            ),
            1400,
        )
    rgb_res.append(res)
R["rgb"] = rgb_res

# ---------------------------------------------------------------- 7. seria pe inaltimi (0003-0007): aceeasi bucata de teren
series = [
    p for p in photos if p["vertical"] and p["id"] in ("0003", "0004", "0005", "0006", "0007")
]
series.sort(key=lambda p: p["alt"])
ref = series[0]
ref_im = cv2.imread(os.path.join(SRC, stem_of(ref["id"]) + "_D.JPG"))
gsd0 = ref["alt"] / F_RGB  # m / pixel
side_m = 1.0
S = int(side_m / gsd0)
cy, cx = ref_im.shape[0] // 2, ref_im.shape[1] // 2
win0 = ref_im[cy - S // 2 : cy + S // 2, cx - S // 2 : cx + S // 2]
_, thr0 = exg_mask(exg_of(win0))
crops, series_res = [], []
for p in series:
    im = cv2.imread(os.path.join(SRC, stem_of(p["id"]) + "_D.JPG"))
    if p is ref:
        crop, score, scale = win0, 1.0, 1.0
    else:
        scale0 = ref["alt"] / p["alt"]
        g_im = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        best = None
        for rot in (False, True):
            tpl0 = cv2.rotate(win0, cv2.ROTATE_180) if rot else win0
            for sc in np.linspace(scale0 * 0.85, scale0 * 1.15, 13):
                tpl = cv2.cvtColor(
                    cv2.resize(tpl0, None, fx=sc, fy=sc, interpolation=cv2.INTER_AREA),
                    cv2.COLOR_BGR2GRAY,
                )
                if tpl.shape[0] >= g_im.shape[0] or tpl.shape[1] >= g_im.shape[1]:
                    continue
                r = cv2.matchTemplate(g_im, tpl, cv2.TM_CCOEFF_NORMED)
                _, mv, _, ml = cv2.minMaxLoc(r)
                if best is None or mv > best[0]:
                    best = (mv, ml, tpl.shape, rot, sc)
        score, (x0, y0), shp, rot, scale = best
        crop = im[y0 : y0 + shp[0], x0 : x0 + shp[1]]
        if rot:
            crop = cv2.rotate(crop, cv2.ROTATE_180)
    m_auto, thr_auto = exg_mask(exg_of(crop))
    m, _ = exg_mask(exg_of(crop), thr0)
    series_res.append(
        {
            "id": p["id"],
            "alt": p["alt"],
            "pixel_mm": round(p["alt"] / F_RGB * 1000, 2),
            "pixeli_pe_latura": crop.shape[0],
            "potrivire": round(float(score), 2),
            "scara_gasita": round(float(scale), 3),
            "scara_asteptata": round(ref["alt"] / p["alt"], 3),
            "acoperire_exg_pct": round(float((m > 0).mean() * 100), 1),
            "acoperire_exg_prag_automat_pct": round(float((m_auto > 0).mean() * 100), 1),
            "prag_automat": round(thr_auto, 3),
            "exg_mediu": round(float(exg_of(crop).mean()), 4),
        }
    )
    crops.append((p, crop, m))
DISP = 420
top = [
    label(
        cv2.resize(c, (DISP, DISP), interpolation=cv2.INTER_NEAREST),
        f"{p['alt']:.1f} m  ({p['alt'] / F_RGB * 1000:.1f} mm/px)",
        0.5,
    )
    for p, c, _ in crops
]
bot = [
    cv2.resize(cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), (DISP, DISP), interpolation=cv2.INTER_NEAREST)
    for _, _, m in crops
]
sep = lambda n: np.full((DISP, 8, 3), 255, np.uint8)
save(
    "inaltimi_real.jpg",
    np.vstack(
        [
            np.hstack(sum([[t, sep(0)] for t in top], [])[:-1]),
            np.full((8, len(top) * DISP + (len(top) - 1) * 8, 3), 255, np.uint8),
            np.hstack(sum([[b, sep(0)] for b in bot], [])[:-1]),
        ]
    ),
    1920,
)

# simulare: aceeasi bucata de la 2,3 m, redusa la detaliul altor inaltimi
sim, sim_top, sim_bot = [], [], []
for H in (ref["alt"], 5, 8, 10, 12, 15, 20):
    gsd = H / F_RGB
    n_px = max(4, int(round(side_m / gsd)))
    small = cv2.resize(win0, (n_px, n_px), interpolation=cv2.INTER_AREA)
    m, _ = (
        exg_mask(exg_of(small), thr0)
        if n_px > 20
        else (((exg_of(small) > thr0) * 255).astype(np.uint8), thr0)
    )
    sim.append(
        {
            "alt": H,
            "pixel_mm": round(gsd * 1000, 1),
            "pixeli_pe_metru": n_px,
            "acoperire_exg_pct": round(float((m > 0).mean() * 100), 1),
            "exg_mediu": round(float(exg_of(small).mean()), 4),
        }
    )
    sim_top.append(
        label(
            cv2.resize(small, (DISP, DISP), interpolation=cv2.INTER_NEAREST),
            f"{H:g} m ({gsd * 1000:.1f} mm/px)",
            0.5,
        )
    )
    sim_bot.append(
        cv2.resize(
            cv2.cvtColor(m, cv2.COLOR_GRAY2BGR), (DISP, DISP), interpolation=cv2.INTER_NEAREST
        )
    )
save(
    "inaltimi_simulat.jpg",
    np.vstack(
        [
            np.hstack(sum([[t, sep(0)] for t in sim_top], [])[:-1]),
            np.full((8, len(sim_top) * DISP + (len(sim_top) - 1) * 8, 3), 255, np.uint8),
            np.hstack(sum([[b, sep(0)] for b in sim_bot], [])[:-1]),
        ]
    ),
    1920,
)

# NDVI pe aceeasi zona, simulat: media NDVI ramane stabila cand pixelii cresc?
stem0 = stem_of(ref["id"])
Rr, _ = band(stem0, "R")
Nn, _ = band(stem0, "NIR")
Rr, _w = ecc_align(Nn, Rr)
Sm = int(side_m / (ref["alt"] / F_MS))
cyy, cxx = Nn.shape[0] // 2, Nn.shape[1] // 2
Rw, Nw = (
    Rr[cyy - Sm // 2 : cyy + Sm // 2, cxx - Sm // 2 : cxx + Sm // 2],
    Nn[cyy - Sm // 2 : cyy + Sm // 2, cxx - Sm // 2 : cxx + Sm // 2],
)
for s in sim:
    n_px = max(2, int(round(side_m / (s["alt"] / F_MS))))
    rs = cv2.resize(Rw, (n_px, n_px), interpolation=cv2.INTER_AREA)
    ns_ = cv2.resize(Nw, (n_px, n_px), interpolation=cv2.INTER_AREA)
    nd = (ns_ - rs) / (ns_ + rs + 1e-9)
    s["ndvi_mediu"] = round(float(nd.mean()), 3)
    s["ndvi_p95"] = round(float(np.percentile(nd, 95)), 3)
R["serie_inaltimi"] = {"latura_m": side_m, "real": series_res, "simulat": sim}

# NDVI din camera (fisier _F), doar vizual
save(
    "f_ndvi_dji_0016.jpg",
    label(
        cv2.imread(os.path.join(SRC, stem_of("0016") + "_F.JPG")),
        "Fisier _F: NDVI colorat de drona (doar vizual)",
    ),
)

with open(os.path.join(OUT, "rezultate.json"), "w", encoding="utf-8") as fh:
    json.dump(R, fh, ensure_ascii=False, indent=1)
print("PPK:", {k: v for k, v in R["ppk"].items() if k not in ("mrk_poze",)})
for v in videos:
    print("video", v["id"], v["pitch"], v.get("unghi_din_imagine"), v["orizont_vizibil"])
for m in ms_res:
    print(
        "MS",
        m["id"],
        m["alt"],
        "V" if m["vertical"] else "O",
        "corel",
        m["corelatie_inainte"],
        m["corelatie_dupa"],
        m["ecc_acceptat"],
        "sol",
        m["ndvi_mod_sol"],
        "med",
        m["ndvi_median"],
        "otsu%",
        m["acoperire_ndvi_otsu_pct"],
        "rob%",
        m["acoperire_ndvi_robust_pct"],
    )
for r in rgb_res:
    print("RGB", r)
print("serie real:", series_res)
print("serie simulat:", sim)
