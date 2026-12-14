"""Genereaza raport.html (autonom, imagini incluse) din rezultate.json + figuri/.
Ruleaza:  py -3 -P raport.py <folder_analiza>
"""

import base64
import html
import json
import os
import re
import statistics
import sys

D = sys.argv[1]
R = json.load(open(os.path.join(D, "rezultate.json"), encoding="utf-8"))
FIG = os.path.join(D, "figuri")
E = html.escape
C1, C2, C3 = "#257de0", "#f47230", "#00b894"  # sloturi categoriale 1-3 (paleta validata)


def img(name, alt, cap=None):
    b = base64.b64encode(open(os.path.join(FIG, name), "rb").read()).decode()
    c = f"<figcaption>{cap}</figcaption>" if cap else ""
    return (
        f'<figure><img loading="lazy" src="data:image/jpeg;base64,{b}" alt="{E(alt)}">{c}</figure>'
    )


def fmt(x, d=1):
    t = f"{x:.{d}f}"
    if t.startswith("-") and float(t) == 0:
        t = t[1:]
    return t.replace(".", ",")


def rng(a, b, d=1, unit=""):
    return f"{fmt(a, d)}{unit}" if abs(a - b) < 0.05 else f"{fmt(a, d)}-{fmt(b, d)}{unit}"


ms = {m["id"]: m for m in R["multispectral"]}
rgb = {r["id"]: r for r in R["rgb"]}
foto = {p["id"]: p for p in R["foto"]}
ppk = R["ppk"]
vids = R["video"]
ser = R["serie_inaltimi"]
ids = [m["id"] for m in R["multispectral"]]
vert = [i for i in ids if ms[i]["vertical"]]
obl = [i for i in ids if not ms[i]["vertical"]]
n_files = len(R["inventar"])
v21t = next(v for v in R["video_transect"] if v["id"] == "0021")
m05, m16 = ms["0005"], ms["0016"]

good_align = [i for i in vert if ms[i]["corelatie_dupa"] > 0.3]
low_align = [i for i in vert if ms[i]["corelatie_dupa"] <= 0.3]
rows_clear = [rgb[i]["distanta_cm"] for i in vert if rgb[i].get("claritate", 0) >= 14]
rows_all = [rgb[i]["distanta_cm"] for i in vert if "distanta_cm" in rgb[i]]
row_med = statistics.median(rows_clear)
sim = ser["simulat"]
sim_by = {round(s["alt"], 1): s for s in sim}
s23, s10, s20 = sim[0], sim_by[10.0], sim_by[20.0]
real = ser["real"]

# ------------------------------------------------------------------ glosar (hover)
GL = [
    (
        r"GNDVI",
        "GNDVI: indice de vegetație calculat din infraroșu și verde. Seamănă cu NDVI, dar e mai sensibil la cantitatea de clorofilă.",
    ),
    (
        r"NDRE",
        "NDRE: indice de vegetație calculat din infraroșu și red-edge. Arată bine clorofila și azotul și nu se «satură» când cultura e deasă.",
    ),
    (
        r"NDVI",
        "NDVI: cel mai folosit indice de vegetație. Plantele sănătoase reflectă mult infraroșu și absorb roșul, așa că valoarea crește cu cât e mai multă plantă verde. Sol gol cam 0,1-0,2, plante rare 0,3-0,6, vegetație deasă peste 0,7.",
    ),
    (
        r"ExG",
        "ExG (Excess Green): cât de verde e un pixel în fotografia color obișnuită. Se calculează din canalele roșu, verde și albastru.",
    ),
    (
        r"RGB",
        "RGB: fotografie color obișnuită, cu trei canale: roșu, verde, albastru (Red, Green, Blue).",
    ),
    (
        r"NIR",
        "NIR: infraroșu apropiat (în jur de 860 nm). Ochiul nu îl vede, dar plantele sănătoase îl reflectă puternic.",
    ),
    (
        r"[Rr]ed-edge",
        "Red-edge: o bandă îngustă (în jur de 730 nm) între roșu și infraroșu. E foarte sensibilă la clorofilă.",
    ),
    (
        r"p95",
        "p95 (percentila 95): valoarea sub care se află 95% din pixeli. Arată nivelul celor mai verzi zone, fără să fie influențat de câțiva pixeli aberanți.",
    ),
    (
        r"[Mm]edian[ăa]?",
        "Mediana: valoarea din mijloc. Jumătate din pixeli au mai puțin, jumătate mai mult. E mai stabilă decât media.",
    ),
    (
        r"Otsu",
        "Otsu: metodă automată de alegere a pragului care separă pixelii în două grupuri (de exemplu plantă și sol). Funcționează bine doar dacă ambele grupuri sunt clar vizibile în imagine.",
    ),
    (
        r"prag(?:ul)? robust",
        "Prag robust: pragul pus mult deasupra valorii obișnuite a solului (valoarea cea mai frecventă plus de 3 ori abaterea ei). Prinde doar pixelii foarte clar verzi.",
    ),
    (
        r"prag(?:ul)? fix",
        "Prag fix: aceeași valoare de separare plantă/sol, stabilită o dată pe poza cea mai clară și folosită apoi neschimbată la toate celelalte. Așa comparațiile sunt corecte.",
    ),
    (
        r"ECC",
        "ECC: algoritm care caută automat cum să miști și să deformezi ușor o imagine ca să se suprapună cât mai bine peste alta.",
    ),
    (
        r"Hough",
        "Transformata Hough: metodă clasică de a găsi linii drepte într-o imagine. Aici o folosim pentru rândurile de semănat văzute din unghi.",
    ),
    (
        r"RTK fix",
        "RTK fix: starea în care corecțiile RTK funcționează complet și poziția e precisă la 1-3 cm. Drona arată «FIX» în aplicație.",
    ),
    (
        r"RTK",
        "RTK: sistem de corecție a GPS-ului în timp real, care poate duce precizia la 1-3 cm. Are nevoie de o sursă de corecții (stație de bază sau rețea NTRIP).",
    ),
    (
        r"PPK",
        "PPK: aceeași corecție ca RTK, dar făcută după zbor, din jurnalele dronei plus datele unei stații de bază de la sol.",
    ),
    (
        r"RTCM",
        "RTCM: formatul standard în care receptoarele de sateliți își transmit măsurătorile și corecțiile.",
    ),
    (
        r"stați(?:e|a|ei|i) de bază",
        "Stație de bază: un receptor de sateliți fix, așezat într-un punct cu coordonate cunoscute. Comparând ce vede ea cu ce vede drona, se pot corecta pozițiile dronei la nivel de centimetru.",
    ),
    (
        r"GNSS",
        "GNSS: numele general pentru sistemele de sateliți de poziționare (GPS american, GLONASS rusesc, Galileo european, BeiDou chinezesc).",
    ),
    (
        r"NTRIP",
        "NTRIP: modul prin care drona primește corecții RTK prin internet, de la o rețea de stații de bază.",
    ),
    (
        r"ROMPOS",
        "ROMPOS: rețeaua națională de stații GNSS de referință a României (ANCPI). Oferă corecții RTK prin NTRIP și date pentru PPK.",
    ),
    (r"RINEX", "RINEX: format standard de fișier pentru observațiile brute de la sateliți."),
    (
        r"DJI Terra",
        "DJI Terra: programul DJI pentru calculator care face hărți și modele 3D din pozele dronelor DJI, inclusiv hărți NDVI și corecție PPK.",
    ),
    (
        r"XMP",
        "XMP: bloc de informații ascuns în fișierul imaginii. DJI scrie acolo poziția, unghiurile și datele de calibrare.",
    ),
    (r"[Nn]adir", "Nadir: camera privește drept în jos, perpendicular pe sol (unghi -90°)."),
    (
        r"[Oo]rtomozaic(?:ul|ului)?",
        "Ortomozaic: o singură hartă mare, la scară, cusută automat din sute de fotografii făcute de sus. Fiecare pixel are coordonate reale.",
    ),
    (
        r"ortorectificat[ăe]",
        "Hartă ortorectificată: imagine corectată geometric, ca o hartă privită perfect de sus, la scară, în care se pot măsura distanțe și suprafețe.",
    ),
    (
        r"[Rr]eflectanț[ăaei]+",
        "Reflectanța: ce procent din lumina care cade pe o suprafață este reflectat înapoi. E o mărime fizică, deci se poate compara între zile diferite.",
    ),
    (
        r"[Ii]rradianț[ăaei]+",
        "Irradianța: cantitatea de lumină solară din acel moment, măsurată de senzorul de pe spatele dronei.",
    ),
    (
        r"[Vv]ignet[aă]r[eiia]+",
        "Vignetarea: marginile unei fotografii ies mai întunecate decât centrul, din cauza lentilei. Se corectează cu o formulă dată de producător.",
    ),
    (
        r"[Pp]aralax[ăaei]+",
        "Paralaxa: un obiect apropiat pare să «sară» când îl privești din două puncte puțin diferite (ca degetul văzut pe rând cu fiecare ochi). Obiectele îndepărtate sar mult mai puțin.",
    ),
    (
        r"[Ff]enotipare",
        "Fenotipare: măsurarea trăsăturilor vizibile ale plantelor (talie, acoperire, culoare, stadiu, vigoare).",
    ),
    (
        r"[Hh]istogram[ăa]",
        "Histograma: un grafic care arată câți pixeli au fiecare valoare. Un «vârf» înseamnă un grup mare de pixeli asemănători.",
    ),
    (
        r"canale(?:le)? spectrale|canal(?:ul)? spectral",
        "Canal spectral (bandă): o imagine care înregistrează doar o anumită culoare a luminii. Camera multispectrală are 4: verde, roșu, red-edge și infraroșu, fiecare cu propria cameră mică.",
    ),
    (
        r"[Mm]ultispectral[ăe]?",
        "Multispectral: cameră care fotografiază separat mai multe culori ale luminii, inclusiv unele pe care ochiul nu le vede (infraroșu).",
    ),
    (
        r"fals-color",
        "Fals-color: imagine în care punem infraroșul, roșul și verdele în locul culorilor obișnuite, ca să vedem diferențele dintre canale.",
    ),
    (
        r"puncte(?:le)? de control la sol",
        "Puncte de control la sol: marcaje vizibile din aer (de exemplu pătrate alb-negru), cu poziția măsurată precis. Ajută hărțile din zile diferite să se suprapună exact.",
    ),
    (
        r"[Cc]orelați[ae]",
        "Corelația: un scor între 0 și 1 care arată cât de bine se potrivesc două imagini. 1 înseamnă potrivire perfectă, 0 deloc.",
    ),
    (
        r"punctul de fugă",
        "Punctul de fugă: locul spre care par să se strângă linii paralele (de exemplu rândurile) într-o poză făcută din unghi. Poziția lui depinde de unghiul camerei.",
    ),
    (
        r"\.SRT",
        "SRT: fișier text salvat de dronă lângă fiecare video, cu poziția, înălțimea și unghiul camerei pentru fiecare cadru.",
    ),
    (
        r"\.MRK",
        "MRK: jurnalul dronei cu momentul exact și calitatea poziției pentru fiecare fotografie.",
    ),
    (r"DNG", "DNG: varianta RAW (neprocesată) a fotografiei color."),
    (
        r"înfrățire",
        "Înfrățire: stadiul în care planta de cereale formează frați (tulpini laterale). Urmează după răsărire.",
    ),
]
GL_RE = re.compile("|".join(f"(?:(?<![\\w.-])(?:{p})(?![\\w-]))" for p, _ in GL))
GL_C = [(re.compile(f"^(?:{p})$"), t) for p, t in GL]
GLD = {}
for p_, t_ in GL:
    GLD[t_.split(":")[0].split(" (")[0]] = t_


def tipify(htmltext):
    parts = re.split(r"(<[^>]+>)", htmltext)
    skip, out = 0, []
    for part in parts:
        if part.startswith("<"):
            tag = re.match(r"</?\s*(\w+)", part)
            name = tag.group(1).lower() if tag else ""
            if name in ("code", "svg", "script", "style", "title", "h1", "a"):
                skip += -1 if part.startswith("</") else (0 if part.endswith("/>") else 1)
            out.append(part)
            continue
        if skip > 0 or not part.strip():
            out.append(part)
            continue

        def rep(m):
            w = m.group(0)
            for rx, t in GL_C:
                if rx.match(w):
                    return f'<span class="t" tabindex="0" data-tip="{E(t)}">{w}</span>'
            return w

        out.append(GL_RE.sub(rep, part))
    return "".join(out)


# ------------------------------------------------------------------ grafice SVG
def axis_y(s, L, W, y, vals, suffix=""):
    for g in vals:
        s.append(
            f'<line x1="{L}" x2="{W}" y1="{y(g):.1f}" y2="{y(g):.1f}" class="grid"/><text x="{L - 6}" y="{y(g) + 4:.1f}" class="tick" text-anchor="end">{fmt(g, 0 if float(g).is_integer() else 1)}{suffix}</text>'
        )


def chart_hist(m):
    W, H, L, B, T = 640, 260, 48, 40, 34
    hist, edges = m["hist"], m["hist_edges"]
    total = sum(hist)
    vals = [h / total * 100 for h in hist]
    vmax = max(vals) * 1.1
    x = lambda v: L + (v - edges[0]) / (edges[-1] - edges[0]) * (W - L - 12)
    y = lambda v: T + (1 - v / vmax) * (H - T - B)
    bw = (W - L - 12) / len(vals)
    s = [
        f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Histograma NDVI captura {m["id"]}">'
    ]
    axis_y(s, L, W - 12, y, range(0, int(vmax) + 1, 2), "%")
    for i, v in enumerate(vals):
        s.append(
            f'<rect x="{L + i * bw + 1:.1f}" y="{y(v):.1f}" width="{bw - 2:.1f}" height="{max(0.5, y(0) - y(v)):.1f}" rx="2" fill="{C1}" class="hov" data-tip="NDVI între {fmt(edges[i], 2)} și {fmt(edges[i + 1], 2)}: {fmt(v, 1)}% din pixeli"/>'
        )
    for t in (-0.2, 0, 0.2, 0.4, 0.6, 0.8, 1.0):
        s.append(
            f'<text x="{x(t):.1f}" y="{H - B + 18}" class="tick" text-anchor="middle">{fmt(t, 1)}</text>'
        )
    s.append(
        f'<text x="{(L + W) / 2}" y="{H - 4}" class="axis" text-anchor="middle">valoarea NDVI</text>'
    )
    for val, name, anchor in (
        (m["prag_otsu"], f"prag Otsu {fmt(m['prag_otsu'], 2)}", "end"),
        (m["prag_robust"], f"prag robust {fmt(m['prag_robust'], 2)}", "start"),
    ):
        xx = x(val)
        s.append(
            f'<line x1="{xx:.1f}" x2="{xx:.1f}" y1="{T - 6}" y2="{H - B}" class="mark"/><text x="{xx + (5 if anchor == "start" else -5):.1f}" y="{T - 12}" class="lab" text-anchor="{anchor}">{name}</text>'
        )
    s.append("</svg>")
    return "".join(s)


def chart_cover():
    series = [
        ("Verde în poza color (ExG)", C1, [rgb[i]["acoperire_exg_pct"] for i in ids]),
        ("NDVI cu prag Otsu", C2, [ms[i]["acoperire_ndvi_otsu_pct"] for i in ids]),
        ("NDVI cu prag robust", C3, [ms[i]["acoperire_ndvi_robust_pct"] for i in ids]),
    ]
    W, H, L, B, T = 960, 300, 44, 54, 16
    vmax = 60
    y = lambda v: T + (1 - v / vmax) * (H - T - B)
    gw = (W - L - 10) / len(ids)
    bw = (gw - 12) / 3
    s = [
        f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Acoperirea cu plante estimată prin trei metode, pentru fiecare captură">'
    ]
    axis_y(s, L, W - 10, y, range(0, vmax + 1, 10), "%")
    for gi, cid in enumerate(ids):
        gx = L + gi * gw + 6
        for si, (name, col, vals) in enumerate(series):
            v = vals[gi]
            bx = gx + si * (bw + 1)
            s.append(
                f'<rect x="{bx:.1f}" y="{y(v):.1f}" width="{bw:.1f}" height="{max(1.5, y(0) - y(v)):.1f}" rx="2" fill="{col}" class="hov" data-tip="Captura {cid} ({fmt(foto[cid]["alt"], 1)} m, {"drept în jos" if ms[cid]["vertical"] else "din unghi"}), {name}: {fmt(v, 1)}%"/>'
            )
        s.append(
            f'<text x="{gx + 1.5 * bw:.1f}" y="{H - B + 16}" class="tick" text-anchor="middle">{cid}</text>'
        )
        s.append(
            f'<text x="{gx + 1.5 * bw:.1f}" y="{H - B + 30}" class="tick" text-anchor="middle">{fmt(foto[cid]["alt"], 1)} m</text>'
        )
    xs = L + len(vert) * gw + 1
    s.append(f'<line x1="{xs:.1f}" x2="{xs:.1f}" y1="{T}" y2="{H - B + 34}" class="mark"/>')
    s.append(
        f'<text x="{L + len(vert) * gw / 2:.1f}" y="{H - 4}" class="axis" text-anchor="middle">drept în jos</text><text x="{xs + (W - 10 - xs) / 2:.1f}" y="{H - 4}" class="axis" text-anchor="middle">din unghi</text>'
    )
    s.append("</svg>")
    leg = "".join(f'<span><i style="background:{c}"></i>{n}</span>' for n, c, _ in series)
    return f'<div class="legend">{leg}</div>' + "".join(s)


def chart_align():
    W, H, L, B, T = 640, 260, 44, 40, 14
    xmax = 7.5
    x = lambda a: L + a / xmax * (W - L - 14)
    y = lambda c: T + (1 - c / 0.6) * (H - T - B)
    s = [
        f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Cât de bine se suprapun canalele, după înălțime și unghi">'
    ]
    axis_y(s, L, W - 14, y, (0, 0.2, 0.4, 0.6))
    for a in range(0, 8):
        s.append(
            f'<text x="{x(a):.1f}" y="{H - B + 18}" class="tick" text-anchor="middle">{a} m</text>'
        )
    s.append(
        f'<text x="{(L + W) / 2}" y="{H - 4}" class="axis" text-anchor="middle">înălțimea dronei</text>'
    )
    for i in ids:
        m = ms[i]
        col = C1 if m["vertical"] else C2
        shape = (
            f'<circle cx="{x(m["alt"]):.1f}" cy="{y(max(0, m["corelatie_dupa"])):.1f}" r="6" fill="{col}" stroke="#fff" stroke-width="2"'
            if m["vertical"]
            else f'<rect x="{x(m["alt"]) - 6:.1f}" y="{y(max(0, m["corelatie_dupa"])) - 6:.1f}" width="12" height="12" rx="2" fill="{col}" stroke="#fff" stroke-width="2"'
        )
        s.append(
            shape
            + f' class="hov" data-tip="Captura {i}, {fmt(m["alt"], 1)} m, {"drept în jos" if m["vertical"] else "din unghi"}: scor {fmt(max(0, m["corelatie_dupa"]), 2)}"/>'
        )
    s.append("</svg>")
    leg = f'<div class="legend"><span><i style="background:{C1};border-radius:50%"></i>drept în jos</span><span><i style="background:{C2}"></i>din unghi</span></div>'
    return leg + "".join(s)


def chart_series():
    """Doua grafice mici, aceeasi axa x (inaltimea)."""
    out = []
    xmax = 21
    for key, title, ymax, ticks, suf, d in (
        ("acoperire_exg_pct", "Plante găsite pixel cu pixel (%)", 6, (0, 2, 4, 6), "%", 1),
        ("ndvi_mediu", "NDVI mediu pe aceeași zonă", 0.5, (0, 0.25, 0.5), "", 3),
    ):
        W, H, L, B, T = 420, 220, 40, 34, 12
        x = lambda a: L + a / xmax * (W - L - 12)
        y = lambda v: T + (1 - v / ymax) * (H - T - B)
        s = [
            f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="{title} în funcție de înălțime">'
        ]
        for g in ticks:
            s.append(
                f'<line x1="{L}" x2="{W - 12}" y1="{y(g):.1f}" y2="{y(g):.1f}" class="grid"/><text x="{L - 5}" y="{y(g) + 4:.1f}" class="tick" text-anchor="end">{fmt(g, 0 if float(g).is_integer() else 2)}{suf}</text>'
            )
        for a in (0, 5, 10, 15, 20):
            s.append(
                f'<text x="{x(a):.1f}" y="{H - B + 16}" class="tick" text-anchor="middle">{a} m</text>'
            )
        pts = " ".join(f"{x(p['alt']):.1f},{y(p[key]):.1f}" for p in sim)
        s.append(
            f'<polyline points="{pts}" fill="none" stroke="{C1}" stroke-width="2" stroke-linejoin="round"/>'
        )
        for p in sim:
            s.append(
                f'<circle cx="{x(p["alt"]):.1f}" cy="{y(p[key]):.1f}" r="4.5" fill="{C1}" stroke="#fff" stroke-width="1.5"/><circle cx="{x(p["alt"]):.1f}" cy="{y(p[key]):.1f}" r="10" fill="transparent" class="hov" data-tip="Simulat la {fmt(p["alt"], 1)} m (1 pixel = {fmt(p["pixel_mm"], 1)} mm): {fmt(p[key], d)}{suf}"/>'
            )
        if key == "acoperire_exg_pct":
            for p in real:
                s.append(
                    f'<rect x="{x(p["alt"]) - 5:.1f}" y="{y(min(p[key], ymax)) - 5:.1f}" width="10" height="10" rx="2" fill="{C2}" stroke="#fff" stroke-width="1.5" class="hov" data-tip="Poza reală {p["id"]}, {fmt(p["alt"], 1)} m: {fmt(p[key], 1)}%"/>'
                )
        s.append("</svg>")
        out.append(f'<div class="sm"><div class="smt">{title}</div>{"".join(s)}</div>')
    leg = f'<div class="legend"><span><i style="background:{C1};border-radius:50%"></i>simulat din poza de la {fmt(sim[0]["alt"], 1)} m</span><span><i style="background:{C2}"></i>pozele reale 0003-0007</span></div>'
    return leg + '<div class="smgrid two">' + "".join(out) + "</div>"


def chart_transect():
    out = []
    for v in R["video_transect"]:
        W, H, L, B, T = 300, 150, 34, 28, 12
        ts, cv = v["t"], v["acoperire"]
        tmax = max(ts) or 1
        vmax = 20
        x = lambda t: L + t / tmax * (W - L - 8)
        y = lambda c: T + (1 - min(c, vmax) / vmax) * (H - T - B)
        pts = " ".join(f"{x(t):.1f},{y(c):.1f}" for t, c in zip(ts, cv))
        s = [
            f'<svg viewBox="0 0 {W} {H}" class="chart small" role="img" aria-label="Procent de verde în video {v["id"]}">'
        ]
        for g in (0, 10, 20):
            s.append(
                f'<line x1="{L}" x2="{W - 8}" y1="{y(g):.1f}" y2="{y(g):.1f}" class="grid"/><text x="{L - 5}" y="{y(g) + 4:.1f}" class="tick" text-anchor="end">{g}%</text>'
            )
        s.append(
            f'<polyline points="{pts}" fill="none" stroke="{C1}" stroke-width="2" stroke-linejoin="round"/>'
        )
        for t, c in zip(ts, cv):
            s.append(
                f'<circle cx="{x(t):.1f}" cy="{y(c):.1f}" r="7" fill="transparent" class="hov" data-tip="secunda {fmt(t, 0)}: {fmt(c, 1)}% verde"/>'
            )
        s.append(
            f'<text x="{L}" y="{H - 6}" class="tick">0 s</text><text x="{W - 8}" y="{H - 6}" class="tick" text-anchor="end">{fmt(tmax, 0)} s</text></svg>'
        )
        meta = next(x for x in vids if x["id"] == v["id"])
        out.append(
            f'<div class="sm"><div class="smt">Video {v["id"]}, la {rng(meta["alt_min"], meta["alt_max"])} m, unghi {fmt(abs(meta["pitch"]), 0)}°</div>{"".join(s)}<div class="smn">între {fmt(v["min"], 1)}% și {fmt(v["max"], 1)}%</div></div>'
        )
    return '<div class="smgrid">' + "".join(out) + "</div>"


def chart_track():
    W, H, P = 640, 330, 30
    xs = [p for v in vids for p in v["x"]] + [p["x"] for p in R["foto_xy"]]
    ys = [p for v in vids for p in v["y"]] + [p["y"] for p in R["foto_xy"]]
    x0, x1, y0, y1 = min(xs) - 2, max(xs) + 2, min(ys) - 2, max(ys) + 2
    sc = min((W - 2 * P) / (x1 - x0), (H - 2 * P) / (y1 - y0))
    X = lambda v: P + (v - x0) * sc
    Y = lambda v: H - P - (v - y0) * sc
    s = [
        f'<svg viewBox="0 0 {W} {H}" class="chart" role="img" aria-label="Pozițiile dronei în timpul sesiunii">'
    ]
    s.append(
        f'<line x1="{W - P - 10 * sc:.1f}" x2="{W - P:.1f}" y1="{H - 10}" y2="{H - 10}" stroke="currentColor" stroke-width="2"/><text x="{W - P - 5 * sc:.1f}" y="{H - 14}" class="tick" text-anchor="middle">10 m</text>'
    )
    s.append(f'<text x="{P}" y="16" class="tick">N ↑</text>')
    for v in vids:
        if len(v["x"]) < 3:
            continue
        pts = " ".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in zip(v["x"], v["y"]))
        s.append(
            f'<polyline points="{pts}" fill="none" stroke="{C1}" stroke-width="2" stroke-linecap="round" class="hov" data-tip="Video {v["id"]}: {fmt(v["distanta_m"], 1)} m parcurși, la {rng(v["alt_min"], v["alt_max"])} m înălțime"/>'
        )
        k = max(range(len(v["x"])), key=lambda i: v["x"][i] ** 2 + v["y"][i] ** 2)
        s.append(
            f'<text x="{X(v["x"][k]) + 6:.1f}" y="{Y(v["y"][k]) + 4:.1f}" class="lab">video {v["id"]}</text>'
        )
    for p in R["foto_xy"]:
        f = foto[p["id"]]
        col = C3 if f["vertical"] else C2
        s.append(
            f'<circle cx="{X(p["x"]):.1f}" cy="{Y(p["y"]):.1f}" r="5" fill="{col}" stroke="#fff" stroke-width="2" class="hov" data-tip="Foto {p["id"]}, {"pe sol" if f["alt"] < 0.3 else fmt(f["alt"], 1) + " m, " + ("drept în jos" if f["vertical"] else "din unghi")}"/>'
        )
    s.append("</svg>")
    leg = f'<div class="legend"><span><i style="background:{C1}"></i>traseu video</span><span><i style="background:{C3};border-radius:50%"></i>foto drept în jos</span><span><i style="background:{C2};border-radius:50%"></i>foto din unghi</span></div>'
    return leg + "".join(s)


def table(head, rows, cls=""):
    h = "".join(f"<th>{c}</th>" for c in head)
    b = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f'<div class="tw"><table class="{cls}"><thead><tr>{h}</tr></thead><tbody>{b}</tbody></table></div>'


# ------------------------------------------------------------------ tabele
cap_rows = []
for k, c in sorted(R["capturi"].items()):
    ora = f"{c['ora'][8:10]}:{c['ora'][10:12]}:{c['ora'][12:14]}"
    if c["tip"] == "video":
        v = next(x for x in vids if x["id"] == k)
        desc = f"video {fmt(v['durata_s'], 0)} s, " + (
            "pe sol"
            if v["alt_max"] < 0.3
            else f"{rng(v['alt_min'], v['alt_max'], 1, ' m')}, unghi {fmt(abs(v['pitch']), 0)}°"
        )
    else:
        f = foto[k]
        desc = ("foto, pe sol, " if f["alt"] < 0.3 else f"foto, {fmt(f['alt'], 1)} m, ") + (
            "drept în jos"
            if f["vertical"]
            else (
                f"unghi {fmt(abs(f['pitch']), 0)}°" if abs(f["pitch"]) > 1 else "camera orizontală"
            )
        )
    st = (
        '<span class="ok">complet</span>'
        if not c["lipsa"]
        else f'<span class="bad">lipsește {", ".join(c["lipsa"])}</span>'
    )
    cap_rows.append([k, ora, desc, st])

pos_rows = []
for f in R["foto"]:
    if f["alt"] <= 0.3:
        pos_rows.append([f"foto {f['id']}", "pe sol", "orizontală", "-", "-", "da"])
        continue
    pos_rows.append(
        [
            f"foto {f['id']}",
            fmt(f["alt"], 2) + " m",
            "drept în jos" if f["vertical"] else fmt(abs(f["pitch"]), 1) + "°",
            fmt(f["dist_centru_m"], 1) + " m",
            fmt(f["pixel_centru_mm"], 2) + " mm",
            "da" if f["orizont_vizibil"] else "nu",
        ]
    )
for v in vids:
    if v["cadre"] < 100:
        continue
    pos_rows.append(
        [
            f"video {v['id']}",
            rng(v["alt_min"], v["alt_max"], 1, " m"),
            fmt(abs(v["pitch"]), 1) + "°",
            f"{fmt(v['distanta_m'], 1)} m parcurși",
            "-",
            "da" if v["orizont_vizibil"] else "nu",
        ]
    )

angle_rows = [
    [
        f"video {v['id']}",
        fmt(abs(v["pitch"]), 1) + "°",
        fmt(v["unghi_din_imagine"], 1) + "°",
        f"{fmt(v['unghi_sus'], 0)}° … {fmt(v['unghi_jos'], 0)}°".replace("…", "până la"),
    ]
    for v in vids
    if "unghi_din_imagine" in v
]

align_rows = [
    [
        i,
        fmt(ms[i]["alt"], 1) + " m",
        "drept în jos" if ms[i]["vertical"] else "din unghi",
        fmt(max(0, ms[i]["corelatie_inainte"]), 2),
        fmt(max(0, ms[i]["corelatie_dupa"]), 2),
    ]
    for i in ids
]

meas_rows = []
for i in ids:
    m, r = ms[i], rgb[i]
    extra = (
        f"{fmt(r['distanta_cm'], 1)} cm"
        if "distanta_cm" in r
        else f"{r.get('randuri_detectate', 0)} rânduri"
    )
    meas_rows.append(
        [
            i,
            fmt(m["alt"], 1) + " m",
            "jos" if m["vertical"] else "unghi",
            fmt(m["ndvi_mod_sol"], 2),
            fmt(m["ndvi_median"], 2),
            fmt(m["ndre_median"], 2),
            fmt(m["gndvi_median"], 2),
            f"{fmt(r['acoperire_exg_pct'], 1)}%",
            f"{fmt(m['acoperire_ndvi_otsu_pct'], 1)}%",
            f"{fmt(m['acoperire_ndvi_robust_pct'], 1)}%",
            fmt(max(0, m["corelatie_dupa"]), 2),
            extra,
        ]
    )

row_rows = [
    [
        i,
        fmt(rgb[i]["alt"], 2) + " m",
        fmt(rgb[i]["pixel_mm"], 2) + " mm",
        fmt(rgb[i]["distanta_cm"], 1) + " cm",
        fmt(rgb[i]["claritate"], 0),
        "da" if rgb[i]["claritate"] >= 14 else "slab",
    ]
    for i in vert
    if "distanta_cm" in rgb[i]
]

irr = {b: [ms[i]["irr"][b] for i in ids] for b in ("G", "R", "RE", "NIR")}
irr_rows = [
    [
        n,
        fmt(min(irr[b]), 0),
        fmt(max(irr[b]), 0),
        fmt((max(irr[b]) - min(irr[b])) / statistics.mean(irr[b]) * 100, 0) + "%",
    ]
    for n, b in (("Verde", "G"), ("Roșu", "R"), ("Red-edge", "RE"), ("NIR", "NIR"))
]

real_rows = [
    [
        p["id"],
        fmt(p["alt"], 1) + " m",
        fmt(p["pixel_mm"], 2) + " mm",
        f"{fmt(p['acoperire_exg_pct'], 1)}%",
        f"{fmt(p['acoperire_exg_prag_automat_pct'], 1)}%",
        fmt(p["scara_asteptata"], 2) if p["id"] != real[0]["id"] else "-",
        fmt(p["scara_gasita"], 2) if p["id"] != real[0]["id"] else "-",
    ]
    for p in real
]
sim_rows = [
    [
        f"{fmt(p['alt'], 1) if p['alt'] < 3 else int(p['alt'])} m"
        + (" (real)" if p is sim[0] else ""),
        fmt(p["pixel_mm"], 1) + " mm",
        f"{fmt(p['acoperire_exg_pct'], 1)}%",
        fmt(p["ndvi_mediu"], 3),
        fmt(p["ndvi_p95"], 2),
    ]
    for p in sim
]

F_RGB, F_MS, W_MS, H_MS = 3725.15, 2170.0, 2592, 1944
stage = {
    3: "Probe mici: numărat plante, acoperire exactă",
    5: "Probe mici, la răsărire",
    8: "Hartă cu detaliu bun acum",
    10: "Hartă principală acum (compromis)",
    12: "Hartă principală, primăvară",
    15: "Cultură deasă",
    20: "Cultură deasă, suprafețe mari",
}
alt_rows = []
for h in (3, 5, 8, 10, 12, 15, 20):
    g_rgb, g_ms = h / F_RGB * 1000, h / F_MS * 1000
    fw, fh = W_MS * g_ms / 1000, H_MS * g_ms / 1000
    n_ha = 10000 / ((fw * 0.30) * (fh * 0.20))
    alt_rows.append(
        [
            f"{h} m",
            f"{fmt(g_rgb, 1)} mm",
            f"{fmt(g_ms, 1)} mm",
            f"{fmt(4 / g_rgb, 1)} pixeli",
            f"~{int(round(n_ha, -1)):,}".replace(",", "."),
            f"~{fmt(n_ha * 46 / 1000, 0)} GB",
            stage[h],
        ]
    )

ppk_types = ", ".join(f"{k} ({v})" for k, v in ppk["rtcm_tipuri"].items())

# ------------------------------------------------------------------ CSS / JS
CSS = r"""
:root{color-scheme:light;--surface:#ffffff;--page:#f6f4ef;--ink:#191919;--ink2:#5f5b53;--line:#e4e0d6;--gold:#b8860b;--gold-bg:#fdf6e3;
--ok:#0a7d24;--ok-bg:#e8f5eb;--warn:#a15c00;--warn-bg:#fff3e0;--bad:#b3261e;--bad-bg:#fdecea;--dark:#060605;--q:#1f5fae;--q-bg:#eaf1fb}
*{box-sizing:border-box}html{scroll-behavior:smooth}
body{margin:0;background:var(--page);color:var(--ink);font:16px/1.6 "Segoe UI",system-ui,-apple-system,Roboto,Arial,sans-serif}
header.hero{background:var(--dark);color:#faf7f0;padding:56px 24px 44px}
.hero .in,main,.toc .in{max-width:1080px;margin:0 auto}
.hero h1{margin:0;font-size:44px;letter-spacing:.16em;font-weight:800}
.hero .bar{width:72px;height:2px;background:#EAB308;box-shadow:0 0 18px 2px rgba(234,179,8,.55);margin:18px 0 22px}
.hero h2{margin:0 0 10px;font-size:22px;font-weight:700;color:#f0ece2}
.hero p{margin:0;color:#b9b4a8;max-width:70ch}
.hero .meta{margin-top:14px;font-size:13px;color:#8a857a}
.hero .t{border-bottom-color:#8a857a}
nav.toc{position:sticky;top:0;z-index:5;background:rgba(246,244,239,.94);backdrop-filter:blur(6px);border-bottom:1px solid var(--line)}
.toc .in{display:flex;gap:4px;overflow-x:auto;padding:8px 24px}
.toc a{white-space:nowrap;color:var(--ink2);text-decoration:none;font-size:14px;padding:6px 10px;border-radius:6px}
.toc a:hover{background:#ebe7dc;color:var(--ink)}
main{padding:8px 24px 80px}section{margin-top:56px}
h2.s{font-size:28px;margin:0 0 6px;letter-spacing:-.01em}
h2.s small{display:block;font-size:13px;font-weight:600;letter-spacing:.12em;color:var(--gold);text-transform:uppercase;margin-bottom:4px}
h3{font-size:19px;margin:32px 0 8px}p,li{max-width:78ch}
.lead{font-size:18px;color:var(--ink2)}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(230px,1fr));gap:14px;margin-top:20px}
.card{background:var(--surface);border:1px solid var(--line);border-radius:12px;padding:18px 18px 14px}
.card h4{margin:0 0 6px;font-size:15px}.card li{font-size:14.5px;color:var(--ink2);margin:4px 0}.card ul{padding-left:18px;margin:6px 0 0}
.card.ok{border-top:4px solid var(--ok)}.card.bad{border-top:4px solid var(--bad)}.card.warn{border-top:4px solid var(--warn)}.card.gold{border-top:4px solid var(--gold)}.card.q{border-top:4px solid var(--q)}
.ok{color:var(--ok)}.bad{color:var(--bad)}.warn{color:var(--warn)}.qq{color:var(--q)}
span.ok,span.bad,span.warn,span.qq{font-weight:700;font-size:13px}
.note{background:var(--gold-bg);border-left:4px solid var(--gold);padding:12px 16px;border-radius:0 8px 8px 0;margin:16px 0;max-width:86ch}
.note.bad{background:var(--bad-bg);border-color:var(--bad)}.note.ok{background:var(--ok-bg);border-color:var(--ok)}.note.q{background:var(--q-bg);border-color:var(--q)}
.note p{margin:4px 0}
.concl{background:var(--surface);border:1px solid var(--line);border-left:4px solid var(--dark);border-radius:0 8px 8px 0;padding:10px 14px;margin:12px 0;font-size:15px;max-width:86ch}
.concl>b:first-child{display:block;font-size:12px;letter-spacing:.1em;text-transform:uppercase;color:var(--gold)}
.tw{overflow-x:auto;margin:14px 0;border:1px solid var(--line);border-radius:10px;background:var(--surface)}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{padding:9px 12px;text-align:left;border-bottom:1px solid var(--line);vertical-align:top}
th{background:#f1eee6;font-weight:650;font-size:13px;color:var(--ink2)}
tbody tr:last-child td{border-bottom:0}td:first-child{font-weight:600}
table.num td:not(:first-child){font-variant-numeric:tabular-nums}
figure{margin:14px 0;background:var(--surface);border:1px solid var(--line);border-radius:10px;overflow:hidden}
figure img{display:block;width:100%;height:auto;cursor:zoom-in}
figcaption{font-size:13.5px;color:var(--ink2);padding:10px 14px}
.g2{display:grid;grid-template-columns:1fr 1fr;gap:14px}.g2 figure{margin:0}
@media (max-width:760px){.g2{grid-template-columns:1fr}.hero h1{font-size:34px}}
.steps{counter-reset:st;list-style:none;padding:0;margin:18px 0}
.steps>li{counter-increment:st;position:relative;padding:0 0 26px 52px;max-width:none}
.steps>li:before{content:counter(st);position:absolute;left:0;top:0;width:34px;height:34px;border-radius:50%;background:var(--dark);color:#EAB308;font-weight:800;display:grid;place-items:center}
.steps>li:not(:last-child):after{content:"";position:absolute;left:16px;top:38px;bottom:4px;width:2px;background:var(--line)}
.steps h4{margin:4px 0 4px;font-size:17px}.steps .how{font-size:14.5px;color:var(--ink2)}
code{font-family:Consolas,"Cascadia Mono",monospace;font-size:.88em;background:#efece4;padding:1px 5px;border-radius:4px}
.chartbox{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:14px 16px 8px;margin:14px 0}
.chartbox h5{margin:0 0 2px;font-size:15px}.chartbox .sub{font-size:13px;color:var(--ink2);margin:0 0 8px}
svg.chart{width:100%;height:auto;display:block;color:var(--ink);overflow:visible}
svg .grid{stroke:#ece9e1;stroke-width:1}svg .tick{font-size:11px;fill:#6b675f}svg .axis{font-size:12px;fill:#6b675f}
svg .lab{font-size:12px;fill:var(--ink);font-weight:600}svg .mark{stroke:var(--ink);stroke-width:1.5;stroke-dasharray:4 3}
svg rect.hov:hover,svg polyline.hov:hover{opacity:.75}
.legend{display:flex;gap:16px;flex-wrap:wrap;font-size:13px;color:var(--ink2);margin:2px 0 8px}
.legend i{display:inline-block;width:12px;height:12px;border-radius:3px;margin-right:6px;vertical-align:-1px}
.smgrid{display:grid;grid-template-columns:repeat(auto-fit,minmax(240px,1fr));gap:12px}.smgrid.two{grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.sm{background:var(--surface);border:1px solid var(--line);border-radius:10px;padding:10px 12px}
.smt{font-size:13px;font-weight:650}.smn{font-size:12.5px;color:var(--ink2)}
.t{border-bottom:1.5px dotted #8f887a;cursor:help;outline:none}
.t:hover,.t:focus{border-bottom-color:var(--gold);background:var(--gold-bg)}
#tip{position:fixed;pointer-events:none;background:#191919;color:#fff;font-size:13px;line-height:1.45;padding:8px 11px;border-radius:7px;opacity:0;transition:opacity .1s;z-index:20;max-width:320px;box-shadow:0 4px 18px rgba(0,0,0,.25)}
#lb{position:fixed;inset:0;background:rgba(0,0,0,.88);display:none;align-items:center;justify-content:center;z-index:30;cursor:zoom-out}
#lb img{max-width:96vw;max-height:94vh}
.check{list-style:none;padding:0}
.check li{padding:10px 0 10px 34px;position:relative;border-bottom:1px solid var(--line);max-width:none}
.check li:before{content:"";position:absolute;left:4px;top:13px;width:16px;height:16px;border:2px solid var(--gold);border-radius:4px}
.check li b{display:block}
.prio{font-size:11px;font-weight:800;letter-spacing:.06em;text-transform:uppercase;padding:2px 7px;border-radius:99px;margin-left:6px;vertical-align:2px}
.p1{background:var(--bad-bg);color:var(--bad)}.p2{background:var(--warn-bg);color:var(--warn)}.p3{background:var(--q-bg);color:var(--q)}
a{color:#1f5fae}
footer{border-top:1px solid var(--line);padding:24px;color:var(--ink2);font-size:13px;text-align:center}
dl.gl{display:grid;grid-template-columns:max-content 1fr;gap:6px 18px;font-size:14.5px}dl.gl dt{font-weight:700}dl.gl dd{margin:0;color:var(--ink2)}
@media print{nav.toc{display:none}section{break-inside:avoid-page}}
"""
JS = r"""
const tip=document.getElementById('tip');
function show(el,x,y){tip.textContent=el.dataset.tip;tip.style.opacity=1;
 const left=Math.min(x+14,innerWidth-tip.offsetWidth-8);let top=y+16;if(top+tip.offsetHeight>innerHeight-8)top=y-tip.offsetHeight-12;
 tip.style.left=Math.max(8,left)+'px';tip.style.top=top+'px'}
document.querySelectorAll('[data-tip]').forEach(el=>{
 el.addEventListener('mousemove',e=>show(el,e.clientX,e.clientY));
 el.addEventListener('mouseleave',()=>tip.style.opacity=0);
 el.addEventListener('focus',()=>{const r=el.getBoundingClientRect();show(el,r.left,r.bottom)});
 el.addEventListener('blur',()=>tip.style.opacity=0)});
const lb=document.getElementById('lb'),lbi=lb.querySelector('img');
document.querySelectorAll('figure img').forEach(i=>i.addEventListener('click',()=>{lbi.src=i.src;lb.style.display='flex'}));
lb.addEventListener('click',()=>lb.style.display='none');
document.addEventListener('keydown',e=>{if(e.key==='Escape')lb.style.display='none'});
"""

n_vert = len(vert)
# ------------------------------------------------------------------ continut
body = f"""
<header class="hero"><div class="in">
<h1>FENIA</h1><div class="bar"></div>
<h2>Raport de analiză: zborul din 3 decembrie 2026</h2>
<p>Versiunea completă, cu toate cele {
    n_files
} fișiere primite. Ce a făcut programul cu imaginile dronei, ce a reușit să măsoare, ce nu și de ce, ce lucruri nu știm încă, cum facem zborurile mai bine și de ce avem nevoie pentru pasul următor.</p>
<div class="meta">Date: <code>E:\\Fenia\\Drona_Footage_Decembrie2026</code> · {n_files} fișiere · {
    fmt(R["total_gb"], 2)
} GB · DJI Mavic 3 Multispectral · lângă Timișoara (45,9612 N, 20,7573 E)</div>
<div class="meta">Cuvintele subliniate punctat au o explicație: țineți mouse-ul pe ele.</div>
</div></header>

<nav class="toc"><div class="in">
<a href="#rezumat">Rezumat</a><a href="#date">1. Ce am primit</a><a href="#zbor">2. Cum s-a zburat</a><a href="#pozitionare">3. Fișierele de poziționare</a><a href="#pasi">4. Ce a făcut programul</a>
<a href="#rezultate">5. Ce a măsurat</a><a href="#limite">6. Ce nu a putut</a><a href="#nestiute">7. Ce nu știm încă</a><a href="#imbunatatiri">8. Cum îmbunătățim</a><a href="#nevoi">9. De refăcut și de cerut</a><a href="#anexa">Anexă</a>
</div></nav>

<main>
<section id="rezumat">
<h2 class="s"><small>Pe scurt</small>Rezumat</h2>
<p class="lead">Acum avem toate pozele. <b>{
    n_vert
} din cele 16 capturi foto sunt făcute drept în jos</b>, de la 0,6 până la 6,8 m, iar cinci dintre ele (0003-0007) sunt o urcare pe verticală deasupra aceluiași loc. Asta ne-a permis să verificăm pe date reale ce se întâmplă cu detaliul când drona urcă. Rămâne problema principală: toate pozele sunt făcute în același loc, nu ca un zbor de cartografiere, așa că <b>încă nu putem da cifre pe fiecare parcelă</b>.</p>
<div class="cards">
<div class="card ok"><h4>Ce a mers</h4><ul>
<li>Cu camera drept în jos, de la ~2 m în sus, cele 4 canale spectrale se suprapun mult mai bine</li>
<li>Distanța dintre rânduri, măsurată automat: cam {fmt(row_med, 0)} cm</li>
<li>NDVI-ul mediu al unei zone rămâne același oricât de sus zburăm</li>
<li>Unghiul camerei din video confirmat și din imagine</li></ul></div>
<div class="card bad"><h4>Ce nu a mers</h4><ul>
<li>Cifre pe parcele: nu avem hartă și nici planul parcelelor</li>
<li>Procentul de plante din NDVI, pixel cu pixel: tot nesigur</li>
<li>Sub ~1,5 m, canalele nu se aliniază nici drept în jos</li>
<li>Numărarea plantelor pixel cu pixel se strică repede cu înălțimea</li></ul></div>
<div class="card warn"><h4>Probleme în date</h4><ul>
<li>RTK nu a primit nicio corecție, deci poziția are precizie de ~1 m</li>
<li>{ppk["fara_solutie"]} poze nu au deloc poziție în jurnalul .MRK</li>
<li>Toate pozele sunt în același loc, deci nu se poate coase o hartă</li>
<li>Nu avem poză cu un panou de calibrare</li></ul></div>
<div class="card q"><h4>Ce nu știm încă</h4><ul>
<li>Mărimea experienței, a parcelelor și a aleilor</li>
<li>Ce soi e în ce parcelă</li>
<li>Distanța reală dintre rânduri la semănat</li>
<li>Ce program de cartografiere și ce echipament are centrul de cercetare</li></ul></div>
<div class="card gold"><h4>Pasul următor</h4><ul>
<li>Un zbor automat de cartografiere, cu camera în jos, peste toată experiența</li>
<li>Hartă principală la ~10 m, plus câteva probe de aproape</li>
<li>RTK cu „FIX” și panou de calibrare</li>
<li>Planul experienței de la centrul de cercetare</li></ul></div>
</div>
</section>

<section id="date">
<h2 class="s"><small>Secțiunea 1</small>Ce am primit</h2>
<p>Au sosit toate fișierele care lipseau: pozele 0002-0012, canalele lipsă de la 0013, un video scurt (0001) și <code>0019_F.MP4</code>. Acum setul e complet.</p>
<div class="tw"><table>
<thead><tr><th>Fișiere</th><th>Ce sunt</th><th>Le putem folosi la măsurători?</th></tr></thead><tbody>
<tr><td><code>_D.JPG</code> și <code>_D.DNG</code></td><td>Poza color de 20 megapixeli și varianta ei DNG</td><td><span class="ok">da</span>, pentru plante, rânduri, distanțe</td></tr>
<tr><td><code>_MS_G</code>, <code>_MS_R</code>, <code>_MS_RE</code>, <code>_MS_NIR</code></td><td>Cele 4 canale spectrale: verde, roșu, red-edge și NIR, fiecare cu datele de calibrare în el</td><td><span class="ok">da</span>, pentru NDVI, NDRE, GNDVI</td></tr>
<tr><td><code>_F.JPG</code> și <code>_F.MP4</code></td><td>Previzualizarea NDVI colorată de dronă</td><td><span class="bad">nu</span>, e doar o imagine colorată</td></tr>
<tr><td><code>_D.MP4</code> și <code>.SRT</code></td><td>Video color și jurnalul lui (poziție și unghi pentru fiecare cadru)</td><td><span class="warn">doar orientativ</span></td></tr>
<tr><td><code>.MRK .obs .nav .bin</code></td><td>Fișierele de poziționare (vezi secțiunea 3)</td><td><span class="warn">da, dar doar împreună cu datele unei stații de bază</span></td></tr>
</tbody></table></div>
<h3>Toate capturile</h3>
{
    img(
        "toate_capturile.jpg",
        "Toate cele 16 capturi foto",
        "Cele 16 capturi foto, cu înălțimea și unghiul fiecăreia. Primele rânduri sunt făcute drept în jos, ultimul rând din unghi.",
    )
}
{table(["Captură", "Ora", "Ce este", "Stare"], cap_rows)}
<p style="font-size:13.5px;color:var(--ink2)">Captura 0002 e făcută cu drona pe sol și camera orizontală, iar video 0001 are sub o secundă, tot de pe sol. Par teste de pornire și nu le folosim la măsurători.</p>
</section>

<section id="zbor">
<h2 class="s"><small>Secțiunea 2</small>Cum s-a zburat</h2>
<p>Toată sesiunea a avut loc pe o suprafață de cam 30 pe 30 de metri, între 12:30 și 12:41:</p>
<div class="chartbox"><h5>Unde a fost drona (vedere de sus)</h5><p class="sub">Traseele video și locurile pozelor, în metri. Țineți mouse-ul pe ele pentru detalii.</p>{
    chart_track()
}</div>
<p>Ordinea a fost: întâi pozele drept în jos (0003-0013), cu drona urcând până la 6,8 m și coborând apoi aproape de sol, apoi pozele din unghi (0014-0017) și la final videoclipurile.</p>
{
    table(
        [
            "Captură",
            "Înălțime",
            "Unghiul camerei",
            "Distanța până la mijlocul pozei",
            "Cât acoperă un pixel la mijloc",
            "Se vede orizontul",
        ],
        pos_rows,
        "num",
    )
}
<h3>Unghiul din videoclipuri, verificat de două ori</h3>
<p>Unghiul camerei e scris de dronă în fișierul .SRT, la fiecare cadru. L-am verificat și independent, din imagine: rândurile de semănat sunt paralele pe teren, dar în poză se strâng spre punctul de fugă, iar poziția lui depinde doar de unghiul camerei.</p>
{
    table(
        [
            "Video",
            "Unghi în jurnal",
            "Unghi calculat din imagine",
            "Ce vede cadrul, de sus până jos",
        ],
        angle_rows,
        "num",
    )
}
<div class="concl"><b>Concluzie</b>Cele două metode se potrivesc la 1-2 grade. Videoclipurile 0019 și 0020 par mai abrupte pentru că orizontul nu intră în cadru: marginea de jos a cadrului privește la peste 60° în jos, cea de sus la ~16°. Unghiul „oficial” e cel din mijloc.</div>
<div class="note bad"><p><b>RTK era pornit, dar nu a primit nicio corecție.</b> Toate pozele au codul de calitate 16 (GPS simplu), nu 50 (RTK fix), iar {
    ppk["fara_solutie"]
} poze ({
    ", ".join(ppk["fara_solutie_poze"])
}) nu au deloc poziție în jurnalul .MRK. Precizia e de aproximativ 1 m pe orizontală și 2,5 m pe verticală. Detalii în secțiunea următoare.</p></div>
</section>

<section id="pozitionare">
<h2 class="s"><small>Secțiunea 3</small>Fișierele de poziționare și programul DJI</h2>
<p>În afară de poze și video, drona a salvat patru fișiere care apar o singură dată pe zbor, toate cu <code>_008_</code> în nume. Sunt fișierele de poziționare. Ele nu se deschid singure: se încarcă, împreună cu pozele, într-un program de cartografiere, de obicei DJI Terra, care le folosește ca să corecteze pozițiile pozelor.</p>
<div class="tw"><table><thead><tr><th>Fișier</th><th>Ce conține</th></tr></thead><tbody>
<tr><td><code>Timestamp.MRK</code></td><td>Momentul exact și poziția dronei pentru fiecare dintre cele {
    ppk["declansari_mrk"]
} poze ({ppk["mrk_poze"][0]}-{ppk["mrk_poze"][-1]})</td></tr>
<tr><td><code>PPKOBS.obs</code></td><td>Semnalele brute de la sateliți, înregistrate de dronă (format RINEX)</td></tr>
<tr><td><code>PPKNAV.nav</code></td><td>Orbitele sateliților</td></tr>
<tr><td><code>PPKRAW.bin</code></td><td>Aceleași date brute, în format RTCM</td></tr>
</tbody></table></div>
<h3>Ce am văzut în ele</h3>
<div class="tw"><table class="num"><thead><tr><th>Ce am verificat</th><th>Rezultat</th></tr></thead><tbody>
<tr><td>Durata înregistrării</td><td>{ppk["epoci"]} măsurători, de {
    round(1 / ppk["interval_s"])
} ori pe secundă, între 12:26 și 12:36 ora locală</td></tr>
<tr><td>Sateliți văzuți simultan</td><td>în medie {ppk["sateliti_median"]} (între {
    ppk["sateliti_min"]
} și {ppk["sateliti_max"]}), din 4 sisteme: GPS, GLONASS, Galileo, BeiDou</td></tr>
<tr><td>Puterea semnalului</td><td>{
    ", ".join(f"{k} {fmt(v, 0)} dB-Hz" for k, v in ppk["snr_median"].items())
}: semnal bun</td></tr>
<tr><td>Mesaje în fișierul .bin</td><td>{
    ppk["rtcm_total"]
} mesaje RTCM valide, toate măsurători proprii ale dronei și orbite</td></tr>
<tr><td>Mesaje de la o stație de bază</td><td><b>{ppk["mesaje_statie_baza"]}</b></td></tr>
</tbody></table></div>
<div class="concl"><b>Concluzie</b>Datele dronei sunt de calitate foarte bună. Dar drona nu a primit nicio corecție de la o stație de bază, de aceea RTK nu a prins semnal fix. Fișierele acestea sunt materia primă pentru corecția PPK: împreună cu înregistrarea unei stații de bază din același interval, poziția fiecărei poze poate trece de la ~1 m la câțiva centimetri. Singure nu ajung. <b>Lipsește fișierul stației de bază pentru 3 decembrie, 12:26-12:37</b> (de exemplu de la ROMPOS).</div>
<h3>Ce poate face DJI Terra</h3>
<ul>
<li>Corecția PPK, dacă primește și datele stației de bază</li>
<li>Coase pozele într-o hartă (ortomozaic), color și pe fiecare canal spectral</li>
<li>Hărți NDVI, NDRE și alți indici, plus model 3D</li>
<li>Hărți de aplicare pentru dronele DJI de stropit</li>
</ul>
<div class="note"><p><b>Limite pentru FENIA.</b> Ca să coasă o hartă, programul are nevoie de zeci sau sute de poze care se suprapun, dintr-un zbor de cartografiere. Cele 16 poze de acum sunt toate în același loc, deci harta nu iese. O recenzie independentă spune că Terra scalează valorile într-un mod nedocumentat (între 0 și 2000), așa că nu știi exact ce reflectanță primești. Și nu știe nimic despre parcele și soiuri: cifrele pe parcelă și clasamentul rămân partea noastră. Putem în schimb porni de la harta făcută de Terra. Nu am verificat ce licență cere Terra pentru partea multispectrală.</p>
<p>Surse: <a href="https://enterprise-insights.dji.com/blog/ppk-post-processed-kinematics-workflow">ghidul PPK DJI</a>, <a href="https://enterprise-insights.dji.com/blog/geospatial-solutions-faq">întrebări frecvente DJI</a>, <a href="https://geonadir.com/multispectral-mapping-made-easy-hands-on-with-the-dji-mavic-3-multispectral-and-terra-app/">test independent Mavic 3M și Terra</a>.</p></div>
</section>

<section id="pasi">
<h2 class="s"><small>Secțiunea 4</small>Ce a făcut programul, pas cu pas</h2>
<p>Totul e calcul: formule și prelucrare clasică de imagine, fără inteligență artificială. Aceleași date dau de fiecare dată aceleași rezultate. Am analizat {
    len(ids)
} capturi: {n_vert} drept în jos și {len(obl)} din unghi.</p>
<ol class="steps">
<li><h4>A verificat ce fișiere avem</h4><p class="how">A grupat cele {
    n_files
} fișiere pe capturi și a verificat dacă fiecare are toate cele 4 canale spectrale. Acum toate sunt complete.</p></li>

<li><h4>A citit informațiile ascunse din fiecare poză</h4><p class="how">Fiecare poză DJI are un bloc XMP cu poziția, calitatea RTK, înălțimea, unghiul camerei și datele de calibrare: nivelul de negru, amplificarea senzorului, timpul de expunere, vignetarea, cum se suprapune canalul peste celelalte și irradianța măsurată de senzorul de lumină. La video, aceleași date vin din fișierele .SRT, cadru cu cadru.</p></li>

<li><h4>A transformat valorile brute în reflectanță</h4><p class="how">Programul corectează numărul dat de senzor cu datele din pasul 2 și apoi împarte la irradianță, ca să scoată efectul luminii din acel moment. Lumina în cele 3 minute de poze:</p>
{table(["Canal", "Irradianță minimă", "Maximă", "Diferență"], irr_rows, "num")}
<div class="concl"><b>Concluzie</b>Lumina a fost stabilă (cer acoperit), deci pozele se pot compara între ele. Fără panou de calibrare, valorile rămân totuși aproximative.</div></li>

<li><h4>A suprapus cele 4 canale spectrale</h4><p class="how">Camera multispectrală are 4 camere mici, una lângă alta: una vede verdele, una roșul, una red-edge și una NIR. Pentru NDVI trebuie suprapuse pixel cu pixel. Programul aplică întâi corecția din fabrică, apoi o corecție automată (ECC), și măsoară cât de bine se potrivesc contururile (corelația, între 0 și 1):</p>
<div class="chartbox"><h5>Cât de bine se suprapun canalele, după corecția automată</h5><p class="sub">Fiecare punct e o captură. Valorile mari înseamnă suprapunere bună.</p>{
    chart_align()
}</div>
{
    table(
        ["Captură", "Înălțime", "Unghi", "Doar corecția din fabrică", "După corecția automată"],
        align_rows,
        "num",
    )
}
<div class="g2">{
    img(
        "aliniere_0005.jpg",
        "Aliniere bună, drept în jos de la 4,7 m",
        "Drept în jos, de la 4,7 m (0005), în fals-color. După corecția automată, frunzele au aceeași culoare pe toată lungimea: canalele cad unul peste altul.",
    )
}{
    img(
        "aliniere_0016.jpg",
        "Aliniere slabă, din unghi de la 0,75 m",
        "Din unghi, de la 0,75 m (0016). Marginile colorate ale țărușului rămân, ba chiar cresc după corecție.",
    )
}</div>
{
    img(
        "aliniere_0010.jpg",
        "Aliniere slabă, drept în jos de la 0,6 m",
        "Drept în jos, dar de la 0,6 m (0010). Frunzele tot au margini roșii și verzi: de atât de aproape, plantele mai înalte și solul sunt la distanțe prea diferite față de cameră.",
    )
}
<div class="concl"><b>Concluzie</b>Asta e cea mai clară dovadă din tot setul. <b>Cu camera drept în jos și de la cel puțin ~2 m</b> (capturile {
    ", ".join(i for i in good_align if ms[i]["alt"] >= 1.8)
}), corecția automată suprapune bine canalele: scorul urcă de la aproape 0 la 0,4-0,6. Din unghi sau de foarte aproape (sub ~1,5 m), nu se poate repara din program, din cauza paralaxei: lucrurile apropiate și cele îndepărtate „sar” diferit. Captura 0003 (2,3 m) e o excepție: acolo corecția automată nu a găsit o potrivire. La 0011 (1,1 m) a mers totuși bine, probabil pentru că solul era mai plat.</div></li>

<li><h4>A calculat indicii de vegetație</h4><p class="how">Din canalele calibrate și suprapuse, programul a calculat pentru fiecare pixel NDVI (vigoare generală), NDRE (clorofilă și azot) și GNDVI.</p>
<div class="g2">{
    img(
        "ndvi_0005.jpg",
        "NDVI drept în jos 0005",
        "NDVI, drept în jos de la 4,7 m (0005). Rândurile apar ca linii paralele.",
    )
}{
    img(
        "ndvi_0016.jpg",
        "NDVI din unghi 0016",
        "NDVI, din unghi de la 0,75 m (0016), pentru comparație.",
    )
}</div>
<div class="concl"><b>Concluzie</b>Plantele au semnal clar în ambele cazuri. Solul gol iese constant pe la 0,29-0,31 în toate pozele, deși în mod normal ar fi 0,1-0,2. Faptul că e mereu aceeași valoare arată o abatere sistematică de calibrare, nu zgomot: se poate corecta cu un panou de calibrare. Pe scurt, indicii sunt <b>buni ca să compari zone între ele în același zbor</b>, dar încă nu ca valori absolute.</div></li>

<li><h4>A separat plantele de sol în poza color</h4><p class="how">Pentru fiecare pixel programul calculează ExG, adică cât de verde e, și alege automat pragul dintre „plantă” și „sol” (metoda Otsu). Analizează partea din mijloc a pozelor drept în jos și partea de jos a celor din unghi (dreptunghiul alb).</p>
{
    img(
        "exg_masca_0010.jpg",
        "Plante detectate 0010",
        "Drept în jos de la 0,6 m (0010): plantele găsite sunt colorate cu galben.",
    )
}
{
    img(
        "exg_detaliu_0010.jpg",
        "Detaliu original și plante detectate",
        "Detaliu mărit din aceeași poză. Plăntuțele sunt găsite bine. Câteva resturi vegetale cu nuanță verzuie sunt prinse greșit.",
    )
}
<div class="concl"><b>Concluzie</b>De aproape (sub ~2 m), metoda dă rezultate stabile: {
    fmt(min(rgb[i]["acoperire_exg_pct"] for i in vert if foto[i]["alt"] < 2), 1)
}-{
    fmt(max(rgb[i]["acoperire_exg_pct"] for i in vert if foto[i]["alt"] < 2), 1)
}% plante. Mai sus, pragul automat începe să prindă și sol (la 5,8 și 6,8 m iese peste 14%). De aceea, pentru comparații corecte, pragul trebuie fixat o singură dată și păstrat la fel (vezi pasul 8).</div></li>

<li><h4>A găsit rândurile și a măsurat distanța dintre ele</h4><p class="how">Din unghi, rândurile se strâng spre orizont, așa că programul caută linii drepte (Hough). Drept în jos, rândurile sunt paralele și se repetă la distanță egală, așa că programul caută tiparul care se repetă și îi măsoară pasul. Înmulțit cu cât acoperă un pixel, pasul dă distanța dintre rânduri în centimetri.</p>
<div class="g2">{
    img(
        "randuri_vertical_0005.jpg",
        "Rânduri drept în jos 0005",
        f"Drept în jos (0005): rânduri găsite la {fmt(rgb['0005']['distanta_cm'], 1)} cm unul de altul.",
    )
}{
    img(
        "randuri_vertical_0013.jpg",
        "Rânduri drept în jos 0013",
        f"Drept în jos (0013): {fmt(rgb['0013']['distanta_cm'], 1)} cm.",
    )
}</div>
{
    table(
        [
            "Captură",
            "Înălțime",
            "1 pixel =",
            "Distanța dintre rânduri",
            "Cât de clar e tiparul",
            "De încredere",
        ],
        row_rows,
        "num",
    )
}
<div class="g2">{
    img(
        "randuri_0017.jpg",
        "Rânduri din unghi 0017",
        f"Din unghi (0017): {rgb['0017']['randuri_detectate']} rânduri găsite.",
    )
}{
    img(
        "randuri_0015.jpg",
        "Rânduri din unghi 0015",
        f"Din unghi (0015): {rgb['0015']['randuri_detectate']} rânduri găsite. La 0014 și 0016 niciunul.",
    )
}</div>
<div class="concl"><b>Concluzie</b>Drept în jos merge pe toate pozele. Unde tiparul e clar, distanța iese între {
    fmt(min(rows_clear), 1)
} și {fmt(max(rows_clear), 1)} cm (mediana {
    fmt(row_med, 1)
} cm). Diferențele vin mai ales din înălțime: drona o măsoară față de punctul de decolare, cu o eroare de câțiva centimetri până la zeci de centimetri, iar o eroare de 10% la înălțime dă 10% la distanță. Dacă cercetătorul ne spune distanța reală la semănat (la cereale e des 12,5 cm), o putem folosi ca riglă: corectăm înălțimea fiecărei poze și apoi toate măsurătorile de lungime și suprafață.</div></li>

<li><h4>A comparat aceeași bucată de teren de la înălțimi diferite</h4><p class="how">Pozele 0003-0007 sunt făcute deasupra aceluiași loc, la {
    ", ".join(fmt(p["alt"], 1) for p in real)
} m. Programul a luat un pătrat de 1 × 1 m din poza de la 2,3 m și l-a căutat automat în celelalte poze. Apoi a numărat plantele cu același prag fix peste tot.</p>
{
    img(
        "inaltimi_real.jpg",
        "Aceeași bucată de teren de la cinci înălțimi",
        "Același metru pătrat, din pozele reale de la 2,3 până la 6,8 m (sus) și plantele găsite (jos). Detaliul scade vizibil, iar pozele de mai sus sunt și puțin neclare.",
    )
}
<p class="how">Ca să vedem ce s-ar întâmpla și mai sus, am luat același pătrat de la 2,3 m și l-am redus la detaliul pe care l-ar avea la 5, 8, 10, 12, 15 și 20 m. E o simulare, nu un zbor real, dar arată corect cum se pierd detaliile.</p>
{
    img(
        "inaltimi_simulat.jpg",
        "Simulare: același metru pătrat la înălțimi mai mari",
        "Simulare: același metru pătrat, cu detaliul de la 2,3 m până la 20 m (sus) și plantele găsite cu același prag fix (jos). Peste ~10 m, frunzele aproape dispar ca pixeli separați.",
    )
}
<div class="chartbox"><h5>Ce se întâmplă cu măsurătorile când drona urcă</h5><p class="sub">Același metru pătrat. Stânga: procentul de plante găsite pixel cu pixel. Dreapta: NDVI-ul mediu al zonei.</p>{
    chart_series()
}</div>
{
    table(
        [
            "Înălțime",
            "1 pixel =",
            "Plante găsite pixel cu pixel",
            "NDVI mediu al zonei",
            "NDVI p95",
        ],
        sim_rows,
        "num",
    )
}
<div class="concl"><b>Concluzie</b>Asta răspunde la întrebarea „nu e 12-20 m prea sus?”. Depinde ce vrem să măsurăm:
<br>• <b>Numărat plante sau acoperire pixel cu pixel:</b> se strică repede. De la {
    fmt(s23["acoperire_exg_pct"], 1)
}% la 2,3 m, scade la {fmt(s10["acoperire_exg_pct"], 1)}% la 10 m și {
    fmt(s20["acoperire_exg_pct"], 1)
}% la 20 m, pentru că frunzele subțiri se amestecă în același pixel cu solul. În pozele reale scade și mai repede ({
    ", ".join(fmt(p["acoperire_exg_pct"], 1) + "%" for p in real)
} de la 2,3 la 6,8 m), pentru că pozele de mai sus sunt și puțin neclare. Pentru asta trebuie zburat jos, sub ~5 m.
<br>• <b>NDVI-ul mediu al unei zone (de exemplu al unei parcele):</b> rămâne practic același ({
    fmt(s23["ndvi_mediu"], 3)
} la 2,3 m și {
    fmt(s20["ndvi_mediu"], 3)
} la 20 m). Un pixel mare care conține și plantă și sol dă exact media lor. Pentru vigoarea pe parcelă, înălțimea contează puțin, iar mai sus canalele se aliniază chiar mai bine.</div></li>

<li><h4>A analizat videoclipurile</h4><p class="how">Din fiecare video a luat câte un cadru pe secundă și a calculat cât verde e în partea de jos a cadrului.</p>
{
    img(
        "video_0021.jpg",
        "Cadre din videoclipul 0021",
        "Patru cadre din videoclipul 0021, filmat la ~1 m cu camera aproape orizontală.",
    )
}
<div class="concl"><b>Concluzie</b>Bune de prezentat și de privit, nu de măsurat. Vezi graficul din secțiunea 5.</div></li>
</ol>
</section>

<section id="rezultate">
<h2 class="s"><small>Secțiunea 5</small>Ce a putut măsura</h2>
{
    table(
        [
            "Captură",
            "Înălțime",
            "Cameră",
            "NDVI sol (cea mai frecventă valoare)",
            "NDVI median",
            "NDRE median",
            "GNDVI median",
            "Plante în poza color (ExG)",
            "NDVI peste pragul Otsu",
            "NDVI peste pragul robust",
            "Suprapunere canale",
            "Rânduri",
        ],
        meas_rows,
        "num",
    )
}
<div class="chartbox"><h5>Cât din sol e acoperit de plante, după trei metode</h5><p class="sub">Fiecare grup e o captură. Același teren, răspunsuri foarte diferite.</p>{
    chart_cover()
}</div>
<div class="note bad"><p><b>De ce diferă atât?</b> Poza color arată 3-9% plante, ceea ce se potrivește cu ce vede ochiul. În NDVI, plantele sunt prea puține ca să formeze un grup separat de sol, așa că un prag automat ghicește: Otsu taie prin mijlocul solului (15-51%), iar pragul robust prinde doar vârfurile cele mai verzi (0-8%).</p>
<p>E un semn bun că <b>în pozele drept în jos cu canalele bine suprapuse</b> (0004, 0005, 0011, 0013) cele trei metode se apropie: Otsu scade la 15-30%, iar pragul robust urcă la 3-8%, aproape de poza color. Deci problema se micșorează cu un zbor făcut corect.</p></div>
<div class="note ok"><p><b>Cum facem NDVI-ul stabil.</b> Zbor drept în jos, de la cel puțin câțiva metri. Panou de calibrare la fiecare zbor. Pentru parcele folosim NDVI-ul mediu (stabil, vezi pasul 8), nu procentul de pixeli peste un prag. Pragul, unde ne trebuie, îl stabilim o singură dată și îl păstrăm la fel tot sezonul. Pe măsură ce cultura crește, problema scade de la sine.</p></div>
<div class="chartbox"><h5>Histograma NDVI, captura 0005 (drept în jos, 4,7 m)</h5><p class="sub">Un singur vârf, cel al solului. Plantele sunt doar o „coadă” spre dreapta.</p>{
    chart_hist(m05)
}</div>
<div class="chartbox"><h5>Cât verde se vede de-a lungul fiecărui videoclip</h5><p class="sub">Un punct pe secundă, aceeași scară (0-20%) la toate.</p>{
    chart_transect()
}</div>
<div class="note"><p>În videoclipul 0021, verdele variază între {fmt(v21t["min"], 1)}% și {
    fmt(v21t["max"], 1)
}% doar pentru că drona se rotește și se mișcă, nu pentru că diferă cultura.</p></div>
</section>

<section id="limite">
<h2 class="s"><small>Secțiunea 6</small>Ce nu a putut face și de ce</h2>
<div class="tw"><table>
<thead><tr><th>Ce vrem (scopul FENIA)</th><th>Stare</th><th>De ce nu se poate acum</th><th>Ce rezolvă problema</th></tr></thead><tbody>
<tr><td>Cifre pe fiecare parcelă</td><td><span class="bad">nu se poate acum</span></td><td>Toate pozele sunt în același loc, deci nu se poate face o hartă ortorectificată. Nu avem nici planul parcelelor</td><td>Zbor de cartografiere și planul experienței</td></tr>
<tr><td>Comparații între soiuri</td><td><span class="bad">nu se poate acum</span></td><td>Nu știm ce soi e în ce parcelă</td><td>Planul experienței</td></tr>
<tr><td>Distanța dintre rânduri</td><td><span class="ok">da, cu o marjă</span></td><td>Măsurată (~{
    fmt(row_med, 0)
} cm), dar depinde de cât de exactă e înălțimea</td><td>Distanța reală de la cercetător, ca riglă</td></tr>
<tr><td>Procentul de plante din NDVI</td><td><span class="warn">nesigur</span></td><td>Plantele sunt prea rare, iar fără panou valorile au o abatere</td><td>Panou de calibrare, NDVI mediu pe parcelă</td></tr>
<tr><td>NDVI comparabil între zile</td><td><span class="warn">aproximativ</span></td><td>Avem doar senzorul de lumină al dronei</td><td>Panou fotografiat la fiecare zbor</td></tr>
<tr><td>Cum evoluează plantele în timp</td><td><span class="bad">nu se poate acum</span></td><td>Avem un singur zbor</td><td>Zboruri repetate la 1-2 săptămâni</td></tr>
<tr><td>Înălțimea plantelor</td><td><span class="bad">nu se poate acum</span></td><td>Se calculează dintr-un model 3D, care cere multe poze suprapuse</td><td>Zbor de cartografiere, ideal cu puncte de control la sol</td></tr>
<tr><td>Numărul de plante răsărite</td><td><span class="warn">doar pe probe</span></td><td>Merge doar de foarte aproape (sub ~5 m) și n-am verificat cu o numărătoare de pe teren</td><td>Probe joase pe câteva zone și numărători pe teren</td></tr>
<tr><td>Poziție precisă a pozelor</td><td><span class="warn">~1 m</span></td><td>RTK fără corecții</td><td>Date ROMPOS pentru PPK sau RTK cu „FIX” la zborul următor</td></tr>
<tr><td>Boli, dăunători, stres</td><td><span class="bad">nu doar prin calcul</span></td><td>Avem nevoie de exemple marcate de un specialist și de un model antrenat</td><td>Observații de teren și etapa de inteligență artificială</td></tr>
<tr><td>Valori reale (producție, biomasă, clorofilă)</td><td><span class="bad">nu fără măsurători la sol</span></td><td>Indicii arată „mai mult” sau „mai puțin”, nu kilograme</td><td>Câteva măsurători pe teren, pe aceleași parcele</td></tr>
</tbody></table></div>
</section>

<section id="nestiute">
<h2 class="s"><small>Secțiunea 7</small>Ce nu știm încă</h2>
<p>Lucrurile de mai jos nu se pot afla din fișiere, dar de ele depinde cum zburăm și cum prelucrăm datele. Până nu le aflăm, le tratăm ca probleme deschise.</p>
<div class="tw"><table>
<thead><tr><th>Ce nu știm</th><th>De ce contează</th><th>Cine poate spune</th><th>Stare</th></tr></thead><tbody>
<tr><td>Suprafața totală a experienței</td><td>De ea depind înălțimea de zbor, câte poze ies, câte baterii și câți GB de date</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Câte parcele sunt și ce mărime are una</td><td>Stabilește grila de parcele</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Cât de late sunt aleile dintre parcele</td><td>Pe alei se bazează găsirea automată a parcelelor pe hartă</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Ce soi e în ce parcelă</td><td>Fără ea nu putem compara soiurile</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Cultura, data semănatului și distanța dintre rânduri</td><td>Stadiul plantelor, calendarul zborurilor și „rigla” pentru corectarea înălțimii</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Ce indicatori contează cel mai mult</td><td>Răsărire, acoperire, vigoare, înălțime, data înspicării? Ordinea schimbă ce construim întâi</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Ce program de cartografiere folosesc (DJI Terra și ce licență, sau altul)</td><td>Dacă au DJI Terra cu partea multispectrală, harta o face Terra. Dacă nu, folosim un program gratuit (OpenDroneMap)</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Au abonament RTK (NTRIP, ROMPOS)?</td><td>Fără el, pozițiile au ~1 m precizie</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
<tr><td>Au panou de calibrare?</td><td>Fără el, NDVI-ul nu se poate compara corect între zile</td><td>Centrul de cercetare</td><td><span class="qq">necunoscut</span></td></tr>
</tbody></table></div>
</section>

<section id="imbunatatiri">
<h2 class="s"><small>Secțiunea 8</small>Cum îmbunătățim zborurile</h2>
<h3>De ce camera în jos</h3>
<p>Văzute de sus, frunzele acoperă o parte din sol, iar „cât sol e acoperit, văzut de sus” e chiar măsura standard în fenotipare. Înălțimea plantelor o calculăm separat, din modelul 3D. Datele de acum o confirmă: drept în jos, rândurile sunt paralele, distanța dintre ele se poate măsura, iar canalele se suprapun bine. Vederile din lateral rămân utile pentru prezentări, ca zbor separat.</p>
<h3>Cât de jos zburăm</h3>
<p>Seria pe înălțimi (pasul 8 din secțiunea 4) arată că depinde de ce măsurăm. De aceea propunem <b>două feluri de zbor</b>:</p>
<ul>
<li><b>Harta principală, peste toată experiența, la ~10 m.</b> Pentru NDVI, NDRE și acoperirea medie pe parcelă. Înălțimea contează puțin pentru aceste valori, iar canalele se aliniază bine.</li>
<li><b>Probe de aproape, la 3-5 m, pe câteva zone.</b> Pentru numărat plante și acoperire exactă, mai ales acum, la răsărire.</li>
</ul>
<p>Tabelul e calculat din datele camerei, pentru o frunză de 4 mm și pentru un hectar, cu suprapunere de 80% înainte și 70% lateral:</p>
{
    table(
        [
            "Înălțime",
            "Un pixel color acoperă",
            "Un pixel multispectral acoperă",
            "O frunză de 4 mm ocupă",
            "Poze pe hectar (aprox.)",
            "Date pe hectar (aprox.)",
            "Potrivit pentru",
        ],
        alt_rows,
        "num",
    )
}
<div class="note q"><p><b>Alegerea finală depinde de mărimea experienței, pe care nu o știm încă.</b> La 3-5 m ies foarte multe poze pe hectar, așa că le folosim doar pe zone mici. Pe măsură ce cultura se îndesește, harta principală poate urca la 12-20 m.</p></div>
<h3>Ce schimbăm la zbor</h3>
<div class="tw"><table><thead><tr><th>Ce</th><th>Acum</th><th>Recomandat</th><th>De ce</th></tr></thead><tbody>
<tr><td>Tipul de zbor</td><td>Manual, pe loc</td><td>Misiune automată de cartografiere („Mapping” sau „Area” în DJI Pilot 2)</td><td>Acoperă toată experiența la fel, de fiecare dată</td></tr>
<tr><td>Unghiul camerei</td><td>11 poze drept în jos, 4 din unghi</td><td><b>-90°</b>, drept în jos (nadir), la toate</td><td>Rânduri paralele, canale aliniate, același detaliu peste tot</td></tr>
<tr><td>Înălțimea</td><td>între 0,6 și 6,8 m</td><td><b>~10 m</b> harta principală, <b>3-5 m</b> probele</td><td>Vezi seria pe înălțimi</td></tr>
<tr><td>Suprapunerea pozelor</td><td>nu e cazul</td><td>80% înainte, 70% lateral</td><td>Necesară ca să cosem harta și să facem modelul 3D</td></tr>
<tr><td>Panou de calibrare</td><td>lipsă</td><td>Panou MicaSense sau Sentera (singurele compatibile cu această dronă), fotografiat înainte și după fiecare zbor</td><td>NDVI corect și comparabil între zile</td></tr>
<tr><td>Poziționare</td><td>RTK pornit, dar fără corecții (~1 m)</td><td>„FIX” verificat înainte de decolare (NTRIP sau ROMPOS), plus 4-5 puncte de control la sol</td><td>Hărțile din zile diferite se suprapun la centimetru</td></tr>
<tr><td>Ora</td><td>12:30, bine</td><td>Între 11 și 14, cam la aceeași oră de fiecare dată</td><td>Umbre mici, lumină asemănătoare</td></tr>
<tr><td>Cât de des</td><td>o dată</td><td>La 7-14 zile, plus la stadiile importante</td><td>Curbe de creștere pentru fiecare soi</td></tr>
<tr><td>Fișierele</td><td>toate primite, bine</td><td>Toate fișierele de pe card, de fiecare dată</td><td>Fără goluri</td></tr>
</tbody></table></div>
<h3>Ce face programul după un zbor corect</h3>
<ol class="steps">
<li><h4>Corectează pozițiile</h4><p class="how">Cu PPK (fișierele de poziționare plus datele unei stații de bază) sau direct din RTK cu „FIX”.</p></li>
<li><h4>Coase pozele într-o hartă</h4><p class="how">Un ortomozaic pentru fiecare canal spectral, plus un model 3D. În DJI Terra, dacă licența permite, sau într-un program gratuit (OpenDroneMap).</p></li>
<li><h4>Calibrează cu panoul</h4><p class="how">Valorile devin reflectanță reală, comparabilă de la o zi la alta.</p></li>
<li><h4>Găsește parcelele singur, după alei</h4><p class="how">Văzute de sus, aleile de pământ dintre parcele ies clar în evidență, iar programul poate desena grila automat. Planul experienței ne trebuie doar ca să știm ce soi e în fiecare dreptunghi.</p></li>
<li><h4>Calculează cifrele pe fiecare parcelă</h4><p class="how">NDVI, NDRE, GNDVI medii, cât de uniformă e parcela, acoperirea, înălțimea și, din probele joase, numărul de plante. Marginile parcelelor se lasă deoparte.</p></li>
<li><h4>Le pune în timp și face clasamentul</h4><p class="how">Un tabel cu fiecare parcelă și fiecare zbor: cum crește fiecare soi și cum se clasează. Se poate exporta în Excel și pe platforma FENIA.</p></li>
</ol>
</section>

<section id="nevoi">
<h2 class="s"><small>Secțiunea 9</small>Ce e de refăcut, ce e de cerut și ce rămâne așa</h2>
<p>Zborul din 3 decembrie a fost un test, făcut la centrul de cercetare. A fost util: am aflat ce merge și ce nu. Mai jos e tot ce nu e în regulă, împărțit după ce facem cu fiecare lucru.</p>

<h3>A. De refăcut, la următoarea captare</h3>
<p>Lucruri care nu se pot repara în datele de acum, dar se rezolvă dacă zborul următor e făcut altfel.</p>
<div class="tw"><table><thead><tr><th>Ce nu a fost în regulă</th><th>De ce contează</th><th>Cum facem data viitoare</th></tr></thead><tbody>
<tr><td>Toate pozele sunt în același loc, făcute manual</td><td>Nu se poate face harta, deci nici cifre pe parcele</td><td>Misiune automată de cartografiere peste toată experiența, cu 80% suprapunere înainte și 70% lateral</td></tr>
<tr><td>4 poze făcute din unghi și videoclipuri din unghi</td><td>Canalele nu se suprapun, iar detaliul diferă de la un capăt la altul al pozei</td><td>Camera la -90°, drept în jos, la toate pozele de măsurat. Videoclipurile din unghi rămân doar pentru prezentări</td></tr>
<tr><td>Poze foarte de aproape (0,6-1,9 m)</td><td>Sub ~1,5 m canalele nu se aliniază</td><td>Harta principală la ~10 m și câteva probe la 3-5 m</td></tr>
<tr><td>RTK pornit, dar fără corecții</td><td>Poziția are ~1 m eroare, iar hărțile din zile diferite nu s-ar suprapune</td><td>Abonament NTRIP (de exemplu ROMPOS) setat în telecomandă și „FIX” verificat pe ecran înainte de decolare</td></tr>
<tr><td>Nicio poză cu panou de calibrare</td><td>NDVI-ul are o abatere constantă (solul iese 0,3 în loc de 0,1-0,2) și nu e comparabil între zile</td><td>Panou MicaSense sau Sentera, fotografiat înainte și după fiecare zbor</td></tr>
<tr><td>Nu există puncte de control la sol</td><td>Hărțile din zile diferite se suprapun mai greu</td><td>4-5 pătrate alb-negru de ~40 cm, măsurate precis și lăsate pe loc tot sezonul</td></tr>
<tr><td>Un singur zbor</td><td>Nu putem urmări cum cresc plantele</td><td>Zboruri la 7-14 zile, la aceeași oră (între 11 și 14)</td></tr>
</tbody></table></div>

<h3>B. De cerut de la centrul de cercetare</h3>
<p>Informații care nu se văd din fișiere și pe care le are doar centrul.</p>
<ul class="check">
<li><b>Planul experienței <span class="prio p1">esențial</span></b>Ce soi e în ce parcelă și cum sunt numerotate parcelele. Ajunge și o poză a schiței din caiet.</li>
<li><b>Mărimea experienței <span class="prio p1">esențial</span></b>Suprafața totală, numărul de parcele, mărimea unei parcele, lățimea aleilor.</li>
<li><b>Cultura, data semănatului, distanța dintre rânduri <span class="prio p2">important</span></b>Distanța la semănat o folosim ca riglă pentru corectarea înălțimii.</li>
<li><b>Ce indicatori îi interesează cel mai mult <span class="prio p2">important</span></b>Răsărire, acoperire, vigoare, înălțime, data înspicării. Ordinea schimbă ce construim întâi.</li>
<li><b>Ce echipament și ce programe au <span class="prio p2">important</span></b>Au DJI Terra și cu ce licență? Au abonament RTK? Au panou de calibrare? Ce lipsește trebuie cumpărat sau înlocuit.</li>
<li><b>Măsurători făcute de ei pe teren <span class="prio p3">pentru calibrare</span></b>Număr de plante pe metru pătrat, înălțime, notele amelioratorului, în zile apropiate de zboruri.</li>
<li><b>Observații despre boli și stres <span class="prio p3">pentru etapa IA</span></b>Exemple marcate de un specialist.</li>
</ul>

<h3>C. Ce rămâne așa la datele de acum</h3>
<div class="tw"><table><thead><tr><th>Problema</th><th>Se mai poate repara?</th></tr></thead><tbody>
<tr><td>Nu se poate face hartă din pozele de acum</td><td><span class="bad">nu</span>. Datele rămân un test, folosit pentru a stabili cum zburăm</td></tr>
<tr><td>Pozițiile pozelor au ~1 m eroare</td><td><span class="warn">parțial</span>. Se pot corecta prin PPK dacă cerem de la ROMPOS datele stației de bază pentru 3 decembrie, 12:26-12:37. Pentru un test nu merită</td></tr>
<tr><td>{ppk["fara_solutie"]} poze fără poziție în jurnal ({
    ", ".join(ppk["fara_solutie_poze"])
})</td><td><span class="bad">nu</span>. Au totuși poziția aproximativă din fișierul pozei</td></tr>
<tr><td>NDVI fără panou de calibrare</td><td><span class="bad">nu</span>. Bun doar pentru comparații în același zbor</td></tr>
</tbody></table></div>

<h3>D. Ce facem noi</h3>
<p>Corecția pozițiilor, harta (în DJI Terra, dacă centrul are licență, sau în OpenDroneMap, care e gratuit), găsirea parcelelor, toate calculele pe parcele și tabelul pe soiuri și pe zile.</p>
</section>

<section id="anexa">
<h2 class="s"><small>Anexă</small>Detalii tehnice și glosar</h2>
<h3>Cum se rulează din nou</h3>
<p>Scripturile sunt în <code>E:\\Fenia\\Analiza_Decembrie2026\\scripts</code>. Au nevoie de Python 3 cu <code>numpy</code> și <code>opencv-python-headless</code>.</p>
<p><code>py -3 -P scripts\\analiza.py E:\\Fenia\\Drona_Footage_Decembrie2026 E:\\Fenia\\Analiza_Decembrie2026</code><br><code>py -3 -P scripts\\raport.py E:\\Fenia\\Analiza_Decembrie2026</code></p>
<p>Toate cifrele sunt în <code>rezultate.json</code>, iar imaginile în <code>figuri\\</code>.</p>
<h3>Glosar</h3>
<dl class="gl">
{
    "".join(
        f"<dt>{n}</dt><dd>{E(t.split(': ', 1)[1])}</dd>"
        for n, t in [
            ("Fenotipare", GL[32][1]),
            ("NDVI", GL[2][1]),
            ("NDRE", GL[1][1]),
            ("GNDVI", GL[0][1]),
            ("ExG", GL[3][1]),
            ("RGB", GL[4][1]),
            ("NIR", GL[5][1]),
            ("Red-edge", GL[6][1]),
            ("Canal spectral", GL[34][1]),
            ("Reflectanță", GL[28][1]),
            ("Irradianță", GL[29][1]),
            ("Nadir", GL[25][1]),
            ("Ortomozaic", GL[26][1]),
            ("RTK", GL[15][1]),
            ("PPK", GL[16][1]),
            ("Stație de bază", GL[18][1]),
            ("DJI Terra", GL[23][1]),
            ("Paralaxă", GL[31][1]),
            ("Otsu", GL[9][1]),
            ("Prag fix", GL[11][1]),
            ("Hough", GL[13][1]),
            ("Corelație", GL[38][1]),
            ("Mediană", GL[8][1]),
            ("p95", GL[7][1]),
        ]
    )
}
</dl>
</section>
</main>
<footer>FENIA · Raport generat automat din datele dronei · calcul determinist, fără IA · 10 decembrie 2026</footer>
<div id="tip"></div><div id="lb"><img alt=""></div>
"""

body = tipify(body)
page = f"""<!DOCTYPE html>
<html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FENIA: raport analiză dronă, 3 decembrie 2026</title>
<style>{CSS}</style></head><body>{body}<script>{JS}</script></body></html>"""
visible = re.sub(r"<[^>]+>", " ", re.sub(r"<(style|script)[^>]*>.*?</\1>", "", page, flags=re.S))
assert "—" not in visible and "–" not in visible, "liniute lungi in text"
out = os.path.join(D, "raport.html")
open(out, "w", encoding="utf-8").write(page)
print(out, round(len(page) / 1e6, 2), "MB", "termeni explicati:", page.count('class="t"'))
