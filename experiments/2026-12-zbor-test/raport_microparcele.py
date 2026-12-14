"""Builds microparcele.html (Romanian) from microparcele.json and figuri_microparcele/.

Usage: python raport_microparcele.py <output-folder-of-microparcele.py>
The style and the hover glossary are the same as in raport.py.
"""

import base64
import html
import json
import os
import re
import sys

import cv2

OUT = sys.argv[1]
D = json.load(open(os.path.join(OUT, "microparcele.json"), encoding="utf-8"))
FIG = os.path.join(OUT, "figuri_microparcele")
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = open(os.path.join(HERE, "raport.py"), encoding="utf-8").read()
CSS = re.search(r'^CSS = r"""(.*?)"""', SRC, re.S | re.M).group(1)
JS = re.search(r'^JS = r"""(.*?)"""', SRC, re.S | re.M).group(1)
E = html.escape


def fmt(x, d=1):
    if x is None:
        return "-"
    s = f"{x:.{d}f}".replace(".", ",")
    return "0" if s.strip("-0,") == "" else s


def img(name, width=1500, q=80):
    im = cv2.imread(os.path.join(FIG, name))
    h, w = im.shape[:2]
    if w > width:
        im = cv2.resize(im, (width, int(h * width / w)), interpolation=cv2.INTER_AREA)
    ok, buf = cv2.imencode(".jpg", im, [cv2.IMWRITE_JPEG_QUALITY, q])
    return "data:image/jpeg;base64," + base64.b64encode(buf.tobytes()).decode()


def fig(name, cap, width=1500):
    return f'<figure><img src="{img(name, width)}" alt="{E(cap)}"><figcaption>{cap}</figcaption></figure>'


GL = [
    (
        "ExG",
        "Indice de verde: 2×verde − roșu − albastru, împărțit la suma lor. Pozitiv pe frunze, aproape zero pe sol și paie.",
    ),
    (
        "miezul rândului",
        "Fâșia de 3 cm (1,5 cm de o parte și de alta) centrată pe linia rândului, unde răsare grâul semănat.",
    ),
    (
        "smoc|smocuri",
        "O porțiune verde continuă pe miezul rândului. Poate fi o plantă sau câteva plante lipite; de aceea e o limită de jos pentru numărul de plante.",
    ),
    (
        "continuitatea",
        "Ce parte din lungimea rândului are verde pe miez, măsurat în pași de 5 mm. 100% = rând fără goluri.",
    ),
    ("mozaic", "O singură imagine de sus, lipită din sute de cadre video aduse pe planul solului."),
    ("alee|alei", "Bandă de sol fără grâu care desparte parcelele pe lungime."),
    ("cărare|cărări", "Bandă fără grâu, de 60-70 cm, care desparte parcelele pe lățime."),
    (
        "pete mici",
        "Puncte verzi sub 25 mm²: prea mici ca să spunem dacă sunt plantă, buruiană sau un fir de mușchi.",
    ),
    (
        "nesigur",
        "Fâșie verde lungă și subțire între rânduri: poate fi o frunză de grâu aplecată sau o buruiană din familia ierburilor.",
    ),
    (
        "cadru de 0,25 m²",
        "Ramă pătrată de 50×50 cm pusă pe sol, în care se numără plantele de mână. Așa se verifică numărătoarea din imagine.",
    ),
    ("acoperire verde", "Procentul din suprafață care e frunză verde văzută de sus."),
]
GL_RE = re.compile("|".join(f"(?:(?<![\\w.-])(?:{p})(?![\\w-]))" for p, _ in GL))
GL_C = [(re.compile(f"^(?:{p})$"), t) for p, t in GL]


def tipify(t):
    parts, skip, out = re.split(r"(<[^>]+>)", t), 0, []
    for part in parts:
        if part.startswith("<"):
            m = re.match(r"</?\s*(\w+)", part)
            if m and m.group(1).lower() in ("code", "svg", "script", "style", "title", "h1", "a"):
                skip += -1 if part.startswith("</") else (0 if part.endswith("/>") else 1)
            out.append(part)
            continue
        if skip > 0:
            out.append(part)
            continue

        def rep(m):
            w = m.group(0)
            for rx, tt in GL_C:
                if rx.match(w):
                    return f'<span class="t" tabindex="0" data-tip="{E(tt)}">{w}</span>'
            return w

        out.append(GL_RE.sub(rep, part))
    return "".join(out)


F = D["foto"]
O = D["oblice"]
V = D["video"]
SEG = V["segmente"]
BL = [b | {"seg": s} for s in SEG for b in s["blocuri"]]
FULL = [b for b in BL if b["randuri"] >= 9]
best_row = max(F, key=lambda r: r["continuitate_pct"] or 0)
cl = [r["smocuri_pe_m"] for r in F]
wd = [r["buruieni_din_verde_pct"] for r in F]
cover = [r["cultura_pct"] for r in F]


def bars(rows, key, label, unit="%", color="#2f8f46", d=1):
    """Horizontal bar chart, one bar per row of `rows`."""
    mx = max(r[key] for r in rows) or 1
    h = 28 * len(rows) + 10
    out = [f'<svg class="chart" viewBox="0 0 640 {h}" role="img" aria-label="{E(label)}">']
    for i, r in enumerate(rows):
        y = 6 + 28 * i
        w = 420 * r[key] / mx
        out.append(f'<text class="lab" x="0" y="{y + 15}">{E(r["_lab"])}</text>')
        out.append(
            f'<rect class="hov" x="150" y="{y}" width="{w:.1f}" height="20" rx="3" fill="{color}"/>'
        )
        out.append(
            f'<text class="tick" x="{150 + w + 6:.1f}" y="{y + 15}">{fmt(r[key], d)}{unit}</text>'
        )
    out.append("</svg>")
    return "".join(out)


for r in F:
    r["_lab"] = f"poza {r['id']} · {fmt(r['alt_m'], 1)} m"
for b in FULL:
    b["_lab"] = f"parcela {b['bloc']}"

rows_foto = "".join(
    f"<tr><td>{r['id']}</td><td>{fmt(r['alt_m'], 2)} m</td><td>{fmt(r['mm_pe_pixel'], 2)} mm</td>"
    f"<td>{fmt(r['suprafata_m2'], 2)} m²</td><td>{r['randuri']}</td><td>{fmt(r['smocuri_pe_m'])}</td>"
    f"<td>{fmt(r['continuitate_pct'], 0)}%</td><td>{fmt(r['cultura_pct'], 1)}%</td>"
    f"<td>{fmt(r['buruieni_pct'], 1)}%</td><td>{fmt(r['nesigur_pct'], 1)}%</td></tr>"
    for r in F
)
rows_obl = "".join(
    f"<tr><td>{r['id']}</td><td>{fmt(r['alt_m'], 2)} m</td><td>{fmt(r['pitch_grade'], 0)}°</td>"
    f"<td>{fmt(r['fasie_m'][0], 1)}-{fmt(r['fasie_m'][1], 1)} m</td><td>{r['randuri']}</td>"
    f"<td>{fmt(r['smocuri_pe_m'])}</td><td>{fmt(r['cultura_pct'], 1)}%</td>"
    f"<td>{fmt(r['buruieni_pct'], 1)}%</td></tr>"
    for r in O
)
rows_bl = "".join(
    f"<tr><td>{b['bloc']}</td><td>{fmt(b['seg']['de_la_m'], 1)}-{fmt(b['seg']['pana_la_m'], 1)} m</td>"
    f"<td>{b['randuri']}</td><td>{b['latime_cm']} cm</td><td>{fmt(b['verde_pct'], 2)}%</td>"
    f"<td>{fmt(b['verde_intre_randuri_pct'], 2)}%</td>"
    f"<td>{'tăiată de marginea imaginii' if b['la_marginea_imaginii'] else 'văzută întreagă'}</td></tr>"
    for b in BL
)
al = V["alei_m"]
spac_all = [x for s in SEG for x in s["distante_cm"] if x < 25]
spac_med = sorted(spac_all)[len(spac_all) // 2]
paths = [x for s in SEG for x in s["distante_cm"] if x >= 40]
probe = [r for r in F if "proba_50cm" in r]
top = max(FULL, key=lambda b: b["verde_pct"])
low = min(FULL, key=lambda b: b["verde_pct"])

body = f"""
<header class="hero"><div class="in">
<h1>FENIA</h1><div class="bar"></div>
<h2>Plante, buruieni și microparcele</h2>
<p>Ce s-a putut măsura din zborul de test, pentru cele trei cereri ale centrului de cercetare. Calcul cu reguli fixe, fără inteligență artificială.</p>
</div></header>
<main>

<section><h2 class="s"><small>Cererea 1</small>Numărarea plantelor</h2>
<p>Pe pozele drepte în jos, de la 0,6 până la 2,3 m, programul găsește singur rândurile (12-15 cm între ele) și numără pe fiecare rând porțiunile verzi separate: <b>{fmt(min(cl))}-{fmt(max(cl))} pe metru de rând</b>. O porțiune poate fi o plantă sau câteva lipite, deci plantele sunt cel puțin atâtea. De la 2,3 m numărătoarea iese la fel ca de la 1 m, iar o poză acoperă 4,5 m².</p>
<div class="g2">{"".join(fig(r["proba_50cm"]["figura"], f"Poza {r['id']}: {r['proba_50cm']['smocuri']} porțiuni numărate pe 50 cm de rând.", 900) for r in probe[:2])}</div>
<p>Pozele oblice dau cifre apropiate, dar doar pe o fâșie de sub 1 m² din fața dronei.</p>
</section>

<section><h2 class="s"><small>Cererea 2</small>Masa foliară, fără buruieni</h2>
<p>Verdele care atinge rândul e socotit grâu, verdele compact dintre rânduri e socotit buruiană. Buruienile sunt <b>{fmt(min(wd), 0)}-{fmt(max(wd), 0)}% din verde</b>, iar grâul rămas acoperă <b>{fmt(min(cover))}-{fmt(max(cover))}% din sol</b>. Asta e suprafața de frunze văzută de sus; în grame se poate da doar legând-o de probe cântărite.</p>
{fig(next(r for r in F if r["id"] == "0013")["figura"], "Poza 0013, de la 1,9 m. Verde: grâu pe rând. Mov: buruieni între rânduri. Albastru: nesigur (frunză aplecată sau buruiană). Galben: rândurile găsite.")}
<div class="chartbox"><h5>Acoperirea cu grâu, fără buruieni</h5><p class="sub">Procent din suprafața pozei, aceeași zonă mică</p>{bars(F, "cultura_pct", "acoperire grâu", "%", "#2f8f46")}</div>
</section>

<section><h2 class="s"><small>Cererea 3</small>Comparația între microparcele</h2>
<p>Pozele de aproape sunt toate pe un singur loc, așa că am folosit filmul 0020: {fmt(V["lungime_m"], 0)} m de câmp, refăcuți ca o imagine văzută de sus. Se văd clar parcelele de circa 10 m lungime, despărțite de alei, și grupuri de câte 10 rânduri între cărări.</p>
{fig(V["figura"], "Filmul 0020 văzut de sus. Portocaliu: aleile dintre parcele. A, B, C: cele trei rânduri de parcele străbătute.", 2000)}
<div class="chartbox"><h5>Verde în parcelele de 10 rânduri</h5><p class="sub">Același zbor, aceeași înălțime și unghi</p>{bars(FULL, "verde_pct", "acoperire verde", "%", "#2f6fb0", 2)}</div>
<p>Între parcele iese o diferență de până la {fmt(top["verde_pct"] / max(low["verde_pct"], 0.01), 0)} ori ({fmt(low["verde_pct"], 1)}% față de {fmt(top["verde_pct"], 1)}%). Dar de la 2,7 m, cu camera înclinată, o frunză are 1-2 pixeli, deci programul prinde doar o parte din plante: comparația arată direcția, nu o cifră pe care să ne bazăm, iar plantele nu se pot număra din film.</p>
<div class="note q"><p>O microparcelă are 4 rânduri, după centru; pe film, între cărări, sunt câte 10. Fără planul experienței nu știm care parcelă e ce genotip.</p></div>
</section>
</main>
<footer>FENIA · cercetarea nr. 2 · calcul determinist, fără inteligență artificială</footer>
<div id="tip"></div><div id="lb"><img alt=""></div>
"""
body = tipify(body)
page = f"""<!DOCTYPE html>
<html lang="ro"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>FENIA: plante, buruieni și microparcele</title>
<style>{CSS}</style></head><body>{body}<script>{JS}</script></body></html>"""
dest = os.path.join(OUT, "microparcele.html")
open(dest, "w", encoding="utf-8").write(page)
print(dest, round(len(page) / 1e6, 2), "MB")
