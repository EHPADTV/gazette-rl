"""
Dessine « La Gazette de l'EHPAD · Édition spéciale Rocket League » (image JPEG).
Même style que la gazette des actus : vert couloir d'hôpital, rouge sonnette,
croix de pharmacie, police Inter.
"""

import io
import os

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
FONT_FILE = os.path.join(HERE, "fonts", "Inter.ttf")

W = 1200
M = 48
GUT = 36

VERT = (31, 111, 102)
VERT_FONCE = (22, 82, 75)
MENTHE = (190, 228, 218)
MENTHE_CLAIR = (232, 244, 240)
ROUGE = (224, 58, 62)
FOND = (247, 245, 240)
ENCRE = (29, 43, 42)
GRIS = (88, 102, 100)
TRAIT = (213, 220, 218)
BLANC = (255, 255, 255)

JOURS = ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi", "dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet", "août",
        "septembre", "octobre", "novembre", "décembre"]

_cache = {}


def F(size, weight="Regular"):
    key = (size, weight)
    if key not in _cache:
        f = ImageFont.truetype(FONT_FILE, size)
        f.set_variation_by_name(weight)
        _cache[key] = f
    return _cache[key]


def fit(text, fnt, width):
    if fnt.getlength(text) <= width:
        return text
    while text and fnt.getlength(text + "…") > width:
        text = text[:-1]
    return text.rstrip() + "…"


def wrap(text, fnt, width, max_lines=None):
    lines, line = [], ""
    for w in text.split():
        t = f"{line} {w}".strip()
        if fnt.getlength(t) <= width:
            line = t
        else:
            if line:
                lines.append(line)
            line = w
    if line:
        lines.append(line)
    if max_lines and len(lines) > max_lines:
        lines = lines[:max_lines]
        lines[-1] = fit(lines[-1] + " …", fnt, width)
    return lines


def centered(d, y, text, fnt, fill, x0=0, width=W):
    d.text((x0 + (width - fnt.getlength(text)) / 2, y), text, font=fnt, fill=fill)


def cross_logo(d, x, y, s):
    """Carré blanc arrondi avec une croix verte, façon enseigne de pharmacie."""
    d.rounded_rectangle([x, y, x + s, y + s], radius=s // 5, fill=BLANC)
    t = s // 4
    m = s // 6
    d.rounded_rectangle([x + (s - t) // 2, y + m, x + (s + t) // 2, y + s - m], radius=3, fill=VERT)
    d.rounded_rectangle([x + m, y + (s - t) // 2, x + s - m, y + (s + t) // 2], radius=3, fill=VERT)


def petite_croix(d, x, y, s, fill=ROUGE):
    t = max(3, s // 3)
    d.rectangle([x + (s - t) // 2, y, x + (s + t) // 2, y + s], fill=fill)
    d.rectangle([x, y + (s - t) // 2, x + s, y + (s + t) // 2], fill=fill)


def pill(d, x, y, text, fnt, bg, fg):
    w = fnt.getlength(text) + 28
    h = fnt.size + 16
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=bg)
    d.text((x + 14, y + 7), text, font=fnt, fill=fg)
    return w, h


def info_card(d, x, y, w, lignes):
    h = 24 + 26 * len(lignes)
    d.rounded_rectangle([x, y, x + w, y + h], radius=14, fill=VERT_FONCE)
    for i, ln in enumerate(lignes):
        f = F(17, "ExtraBold") if i == 0 else F(15, "Medium")
        c = BLANC if i == 0 else MENTHE
        centered(d, y + 12 + 26 * i, fit(ln, f, w - 16), f, c, x, w)


def check(d, x, y, s, fill=VERT):
    d.line([(x, y + s * 0.55), (x + s * 0.38, y + s * 0.9), (x + s, y + s * 0.1)], fill=fill, width=3)


def date_fr(dt):
    return f"{JOURS[dt.weekday()].capitalize()} {dt.day} {MOIS[dt.month - 1]} {dt.year}"


class Col:
    def __init__(self, width):
        self.w = width
        self.img = Image.new("RGBA", (width, 6000), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.img)
        self.y = 0

    def section(self, titre):
        if self.y:
            self.y += 26
        f = F(22, "Black")
        petite_croix(self.d, 0, self.y + 5, 18)
        self.d.text((28, self.y), titre.upper(), font=f, fill=ROUGE)
        tw = 28 + f.getlength(titre.upper())
        self.d.line([(tw + 14, self.y + 15), (self.w, self.y + 15)], fill=TRAIT, width=2)
        self.y += 44

    def kicker(self, text):
        f = F(14, "Bold")
        self.d.text((0, self.y), fit(text.upper(), f, self.w), font=f, fill=GRIS)
        self.y += 24

    def crop(self):
        return self.img.crop((0, 0, self.w, max(1, self.y)))


def _suivie(d, x, cy):
    petite_croix(d, x, cy - 7, 14)
    return 22


def scoreboard(col, m, suivies):
    d, w, y = col.d, col.w, col.y
    h, box = 50, 42
    cx = w // 2
    ga = m["gagnant"] == "1"
    d.rounded_rectangle([0, y, w, y + h], radius=12, fill=BLANC, outline=TRAIT, width=1)
    fw, fl = F(20, "ExtraBold"), F(20, "Regular")
    zone = cx - box - 22
    sa = "FF" if m["forfait"] and not ga else ("–" if m["sa"] is None else str(m["sa"]))
    sb = "FF" if m["forfait"] and ga else ("–" if m["sb"] is None else str(m["sb"]))
    xa = 14
    if m["a"] in suivies:
        xa += _suivie(d, xa, y + h / 2)
    na = fit(m["a"], fw if ga else fl, zone - xa)
    d.text((xa, y + 13), na, font=fw if ga else fl, fill=ENCRE if ga else GRIS)
    xe = w - 14
    if m["b"] in suivies:
        petite_croix(d, xe - 14, y + h / 2 - 7, 14)
        xe -= 22
    fb = fl if ga else fw
    nb = fit(m["b"], fb, xe - (cx + box + 22))
    d.text((xe - fb.getlength(nb), y + 13), nb, font=fb, fill=GRIS if ga else ENCRE)
    fs = F(24, "Black")
    for i, (s, win) in enumerate(((sa, ga), (sb, not ga))):
        x0 = cx - box - 4 if i == 0 else cx + 4
        if win:
            d.rounded_rectangle([x0, y + 4, x0 + box, y + h - 4], radius=8, fill=VERT)
            c = BLANC
        else:
            d.rounded_rectangle([x0, y + 4, x0 + box, y + h - 4], radius=8, fill=MENTHE_CLAIR)
            c = GRIS
        d.text((x0 + (box - fs.getlength(s)) / 2, y + 9), s, font=fs, fill=c)
    col.y += h + 10


def table(col, bilan, suivies, max_lignes=8):
    d, w = col.d, col.w
    col.kicker(f"Bilan · {bilan['tournoi']}")
    cols = [("#", 40, "c"), ("ÉQUIPE", w - 40 - 3 * 62, "l"), ("V", 62, "c"), ("D", 62, "c"), ("+/−", 62, "c")]
    fh, fr, fb = F(14, "Bold"), F(18, "Regular"), F(18, "ExtraBold")
    top = col.y
    n = min(max_lignes, len(bilan["lignes"]))
    d.rounded_rectangle([0, top, w, top + 36 + 36 * n], radius=12, fill=BLANC, outline=TRAIT)
    d.rounded_rectangle([0, top, w, top + 36], radius=12, fill=VERT)
    d.rectangle([0, top + 24, w, top + 36], fill=VERT)
    x = 0
    for t, cw, a in cols:
        tx = x + (cw - fh.getlength(t)) / 2 if a == "c" else x + 10
        d.text((tx, top + 10), t, font=fh, fill=BLANC)
        x += cw
    col.y += 36
    for i, l in enumerate(bilan["lignes"][:n]):
        y = col.y
        if i % 2 == 1:
            d.rectangle([1, y, w - 1, y + 36 - (1 if i == n - 1 else 0)], fill=MENTHE_CLAIR)
        suivie = l["equipe"] in suivies
        f = fb if i == 0 or suivie else fr
        diff = f"+{l['diff']}" if l["diff"] > 0 else (f"−{-l['diff']}" if l["diff"] < 0 else "0")
        x = 0
        for (t, cw, a), v in zip(cols, [str(i + 1), l["equipe"], str(l["v"]), str(l["d"]), diff]):
            if a == "l":
                tx = x + 10
                if suivie:
                    tx += _suivie(d, tx, y + 18)
                d.text((tx, y + 7), fit(v, f, cw - (tx - x) - 6), font=f, fill=ENCRE)
            else:
                d.text((x + (cw - f.getlength(v)) / 2, y + 7), v, font=f, fill=ENCRE)
            x += cw
        col.y += 36
    if n and n % 2 == 0:
        d.rounded_rectangle([0, top, w, col.y], radius=12, outline=TRAIT)
    col.y += 16


def programme(col, items, suivies):
    d, w = col.d, col.w
    fh, fs = F(20, "Black"), F(15, "Medium")
    hw = fh.getlength("00 h 00") + 14
    for m in items:
        y = col.y
        d.text((0, y + 1), m["heure"], font=fh, fill=VERT)
        x = hw
        if m["a"] in suivies or m["b"] in suivies:
            x += _suivie(d, x, y + 13)
        aff = f"{m['a']} vs {m['b']}"
        ft = F(19, "Bold")
        while ft.getlength(aff) > w - x and ft.size > 15:
            ft = F(ft.size - 1, "Bold")
        d.text((x, y + 2 + (19 - ft.size) // 2), fit(aff, ft, w - x), font=ft, fill=ENCRE)
        info = " · ".join(filter(None, [f"BO{m['bo']}" if m["bo"] else "", m["tournoi"]]))
        d.text((hw, y + 30), fit(info, fs, w - hw), font=fs, fill=GRIS)
        col.y += 60


def mercato(col, items):
    d, w = col.d, col.w
    fj, fr = F(19, "ExtraBold"), F(16, "Medium")
    for t in items:
        y = col.y
        d.text((0, y), fit(t["joueur"], fj, w), font=fj, fill=ENCRE)
        ligne = f"{t['de'] or 'sans équipe'}  →  {t['vers'] or 'libre'}" + (f"  ({t['role']})" if t["role"] else "")
        d.text((0, y + 28), fit(ligne, fr, w), font=fr, fill=GRIS)
        col.y += 58


def presse(col, items, rumeurs=False, page_detail=None):
    d, w = col.d, col.w
    ft, fs = F(19, "Bold"), F(14, "SemiBold")
    for s in items:
        for ln in wrap(s["titre"], ft, w, 3):
            d.text((0, col.y), ln, font=ft, fill=ENCRE)
            col.y += 25
        if rumeurs:
            note = "Non confirmé · " + ", ".join(s["medias"][:3])
            d.text((0, col.y + 3), fit(note, fs, w), font=fs, fill=ROUGE)
        else:
            check(d, 0, col.y + 4, 13)
            if s["officiel"]:
                note = f"Officiel · {s['officiel']}"
            elif s["liquipedia"] and s["nb_sources"] < 2:
                note = "Confirmé par Liquipedia · " + ", ".join(s["medias"][:2])
            else:
                note = f"Confirmé par {s['nb_sources']} médias · " + ", ".join(s["medias"][:3])
            if page_detail and s.get("detail") and s.get("_place", True):
                note = f"À lire en page {s.get('_page') or page_detail} · " + note
            d.text((20, col.y + 3), fit(note, fs, w - 20), font=fs, fill=VERT)
        col.y += 36


def _photo(url, w, h):
    if not url:
        return None
    try:
        import requests
        from PIL import ImageOps
        r = requests.get(url, timeout=10, headers={"User-Agent": "Mozilla/5.0"})
        r.raise_for_status()
        img = ImageOps.fit(Image.open(io.BytesIO(r.content)).convert("RGB"), (w, h), Image.LANCZOS)
    except Exception:
        return None
    masque = Image.new("L", (w, h), 0)
    ImageDraw.Draw(masque).rounded_rectangle([0, 0, w - 1, h - 1], radius=16, fill=255)
    out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    out.paste(img, (0, 0), masque)
    return out


def _separateur(width):
    img = Image.new("RGBA", (width, 30), (0, 0, 0, 0))
    ImageDraw.Draw(img).line([(0, 2), (width, 2)], fill=TRAIT, width=2)
    return img


def article_detaille(width, s):
    """Un article de presse développé : titre, photo, texte, et où le lire en entier."""
    c = Col(width)
    d = c.d
    kf = F(14, "Bold")
    if s["officiel"]:
        etiquette = f"OFFICIEL · {s['officiel'].upper()}"
    elif s["liquipedia"] and s["nb_sources"] < 2:
        etiquette = "CONFIRMÉ PAR LIQUIPEDIA"
    else:
        etiquette = f"CONFIRMÉ PAR {s['nb_sources']} MÉDIAS"
    pw, ph = pill(d, 0, c.y, "✓ " + etiquette if False else etiquette, kf, VERT, BLANC)
    medias = " · ".join(s["medias"][:4])
    d.text((pw + 12, c.y + 7), fit(medias.upper(), kf, width - pw - 12), font=kf, fill=GRIS)
    c.y += ph + 14
    fh = F(32, "Black")
    for ln in wrap(s["titre"], fh, width, 3):
        d.text((0, c.y), ln, font=fh, fill=ENCRE)
        c.y += 40
    c.y += 10
    fb = F(18, "Regular")
    paras = s.get("detail") or []
    photo = _photo(s.get("image"), 420, 270) if s.get("image") else None
    tx, tw, bas = 0, width, c.y
    if photo:
        c.img.paste(photo, (0, c.y), photo)
        tx, tw, bas = 420 + 28, width - 448, c.y + 270
    ty = c.y
    for i, p in enumerate(paras):
        lignes = wrap(p, fb, tw if ty < bas else width)
        for ln in lignes:
            if photo and ty >= bas and tx:
                tx, tw = 0, width                # le texte passe sous la photo
                lignes_rest = wrap(" ".join(lignes[lignes.index(ln):]), fb, width)
                for l2 in lignes_rest:
                    d.text((0, ty), l2, font=fb, fill=ENCRE)
                    ty += 27
                break
            d.text((tx, ty), ln, font=fb, fill=ENCRE)
            ty += 27
        ty += 10
    if not paras:
        d.text((tx, ty), "Le texte de l'article n'a pas pu être récupéré : voir le lien sous la gazette.",
               font=F(16, "Medium"), fill=GRIS)
        ty += 30
    c.y = max(ty, bas) + 8
    src = s.get("source_detail")
    pied = (f"Extrait de {src} · " if src else "") + "Articles complets : liens sous la gazette"
    fs = F(14, "SemiBold")
    check(d, 0, c.y + 3, 13)
    d.text((20, c.y + 2), fit(pied, fs, width - 20), font=fs, fill=VERT)
    c.y += 40
    return c.crop()


MAX_PAGES = 3
CORPS_MAX = 1500       # hauteur maximale du contenu d'une page (en pixels)


def _bloc(width, dessin):
    """Dessine un morceau de contenu (sans titre de rubrique) et le renvoie en image."""
    c = Col(width)
    dessin(c)
    return c.crop()


def _titre(width, texte):
    c = Col(width)
    c.section(texte)
    c.y -= 4
    return c.crop()


def _blocs(ed, lw, rw, page_detail=None):
    """Découpe le contenu en petits blocs, rangés par colonne et par rubrique."""
    suivies = set(ed["suivies"])
    une = ed.get("une")
    gauche, droite = [], []
    detail = any(x.get("detail") for x in ed["presse"])

    for tournoi, matchs in ed["resultats"]:
        for i in range(0, len(matchs), 10):
            part = matchs[i:i + 10]

            def d(c, t=tournoi, part=part):
                c.kicker(t)
                for m in part:
                    scoreboard(c, m, suivies)
                c.y += 8
            gauche.append(("Les résultats", _bloc(lw, d)))
    for b in ed["tableaux"]:
        gauche.append(("Le tableau", _bloc(lw, lambda c, b=b: table(c, b, suivies))))

    def morceaux(rubrique, items, taille, fn):
        for i in range(0, len(items), taille):
            droite.append((rubrique, _bloc(rw, lambda c, part=items[i:i + taille]: fn(c, part))))

    morceaux("Au programme", ed["programme"], 4, lambda c, p: programme(c, p, suivies))
    morceaux("Le mercato", ed["mercato"], 4, mercato)
    autres = ed["presse"] if detail else [x for x in ed["presse"] if not une or x["titre"] != une["titre"]]
    morceaux("Dans la presse", autres, 2, lambda c, p: presse(c, p, page_detail=page_detail))
    morceaux("Ça jase au réfectoire", ed.get("rumeurs") or [], 2, lambda c, p: presse(c, p, rumeurs=True))
    return gauche, droite


def _paginer(blocs, hauteur_page1, largeur):
    """Range les blocs d'une colonne dans des pages, avec le titre de rubrique en haut de chaque page."""
    pages, page, h, derniere, vues = [], [], 0, None, set()
    limite = hauteur_page1
    for rubrique, img in blocs:
        titre = None
        if rubrique != derniere:
            titre = _titre(largeur, rubrique + (" (suite)" if rubrique in vues else ""))
        besoin = img.height + (titre.height + 26 if titre else 0)
        if page and h + besoin > limite:
            pages.append(page)
            page, h, limite = [], 0, CORPS_MAX
            titre = _titre(largeur, rubrique + (" (suite)" if rubrique in vues else ""))
            besoin = img.height + titre.height
        if titre:
            if page:
                page.append(Image.new("RGBA", (largeur, 26), (0, 0, 0, 0)))
            page.append(titre)
        page.append(img)
        h += besoin
        derniere = rubrique
        vues.add(rubrique)
    if page:
        pages.append(page)
    return pages


def _entete_complet(ed, inner):
    top = Image.new("RGB", (W, 1000), FOND)
    d = ImageDraw.Draw(top)
    small = F(16, "Medium")
    d.rectangle([0, 0, W, 44], fill=VERT_FONCE)
    d.text((M, 13), f"N° {ed['numero']}", font=small, fill=MENTHE)
    centered(d, 13, date_fr(ed["maintenant"]), small, MENTHE)
    d.text((W - M - small.getlength(ed["nom_edition"]), 13), ed["nom_edition"], font=small, fill=MENTHE)

    y = 44
    card_w = 170
    title_w = inner - 2 * (card_w + 24)
    logo = 64
    tf = F(60, "Black")
    while tf.getlength(ed["titre"]) + logo + 18 > title_w and tf.size > 30:
        tf = F(tf.size - 2, "Black")
    band_h = 190
    d.rectangle([0, y, W, y + band_h], fill=VERT)
    total = logo + 18 + tf.getlength(ed["titre"])
    tx = (W - total) / 2
    ty = y + 42
    cross_logo(d, int(tx), int(ty + (tf.size - logo) // 2 + 6), logo)
    d.text((tx + logo + 18, ty), ed["titre"], font=tf, fill=BLANC)
    tag = F(19, "Medium")
    while tag.getlength(ed["sous_titre"]) > title_w + 120 and tag.size > 13:
        tag = F(tag.size - 1, "Medium")
    centered(d, ty + tf.size + 28, ed["sous_titre"], tag, MENTHE)
    card_y = y + (band_h - (24 + 3 * 26)) // 2
    info_card(d, M, card_y, card_w, ed["carte_gauche"])
    info_card(d, W - M - card_w, card_y, card_w, ed["carte_droite"])
    y += band_h

    d.rectangle([0, y, W, y + 46], fill=ROUGE)
    centered(d, y + 12, ed["bandeau"].upper(), F(18, "Black"), BLANC)
    y += 46 + 32

    une = ed.get("une")
    if une:
        pw, ph = pill(d, M, y, "À LA UNE", F(15, "Bold"), ROUGE, BLANC)
        d.text((M + pw + 14, y + 7), fit(une["kicker"].upper(), F(15, "Bold"), inner - pw - 14),
               font=F(15, "Bold"), fill=GRIS)
        y += ph + 16
        fh = F(50, "Black")
        for ln in wrap(une["titre"], fh, inner, 2):
            d.text((M, y), ln, font=fh, fill=ENCRE)
            y += 60
        if une.get("chapo"):
            fc = F(21, "Regular")
            for ln in wrap(une["chapo"], fc, inner, 2):
                d.text((M, y + 4), ln, font=fc, fill=GRIS)
                y += 30
        y += 18
        d.line([(M, y), (W - M, y)], fill=TRAIT, width=2)
        y += 26
    return top.crop((0, 0, W, y))


def _entete_suite(ed, num, total, rubrique=None):
    """En-tête plus court pour les pages 2 et 3."""
    h = 44 + 96 + 40
    top = Image.new("RGB", (W, h + 30), FOND)
    d = ImageDraw.Draw(top)
    small = F(16, "Medium")
    d.rectangle([0, 0, W, 44], fill=VERT_FONCE)
    d.text((M, 13), f"N° {ed['numero']}", font=small, fill=MENTHE)
    centered(d, 13, date_fr(ed["maintenant"]), small, MENTHE)
    d.text((W - M - small.getlength(ed["nom_edition"]), 13), ed["nom_edition"], font=small, fill=MENTHE)
    d.rectangle([0, 44, W, 140], fill=VERT)
    tf = F(38, "Black")
    logo = 46
    total_w = logo + 14 + tf.getlength(ed["titre"])
    tx = (W - total_w) / 2
    cross_logo(d, int(tx), 69, logo)
    d.text((tx + logo + 14, 70), ed["titre"], font=tf, fill=BLANC)
    pf = F(16, "Black")
    page_txt = f"PAGE {num}/{total}"
    pw = pf.getlength(page_txt) + 28
    d.rounded_rectangle([W - M - pw, 74, W - M, 108], radius=17, fill=VERT_FONCE)
    d.text((W - M - pw + 14, 82), page_txt, font=pf, fill=BLANC)
    d.rectangle([0, 140, W, 180], fill=ROUGE)
    centered(d, 150, (ed["bandeau"] + " · " + (rubrique or "suite")).upper(), F(16, "Black"), BLANC)
    return top


def _pied(page, ed, num, total, suite):
    pd = ImageDraw.Draw(page)
    foot_h = 96
    fy = page.height - foot_h
    pd.rectangle([0, fy, W, page.height], fill=VERT)
    texte = (f"Suite en page {num + 1} · " if suite else "") + ed["pied"]
    centered(pd, fy + 20, texte, F(18, "Bold"), BLANC)
    note = "Scores, tableaux et mercato : Liquipedia (CC BY-SA) · Actus recoupées entre plusieurs médias"
    if ed["suivies"]:
        note = "Croix rouge = équipe suivie · " + note
    if total > 1:
        note = f"Page {num}/{total} · " + note
    nf = F(14, "Medium")
    centered(pd, fy + 56, fit(note, nf, W - 2 * M), nf, MENTHE)


def render(ed):
    """
    Renvoie une liste d'images JPEG (1 à 3 pages selon la quantité d'infos).
    ed : numero, maintenant (local), nom_edition, titre, bandeau, sous_titre, carte_gauche,
         carte_droite, pied, une, resultats [(tournoi, [matchs])], tableaux, programme,
         mercato, presse, rumeurs, suivies
    """
    inner = W - 2 * M
    lw = int(inner * 0.57)
    rw = inner - lw - GUT
    top1 = _entete_complet(ed, inner)
    corps1 = max(700, CORPS_MAX + 250 - top1.height)

    articles = [x for x in ed["presse"] if x.get("detail")]
    blocs_art = [article_detaille(inner, x) for x in articles]

    def terrain(page_detail):
        g, dr = _blocs(ed, lw, rw, page_detail)
        if not g or not dr:
            g, dr = _blocs(ed, inner, inner, page_detail)
            return _paginer(g + dr, corps1, inner), []
        return _paginer(g, corps1, lw), _paginer(dr, corps1, rw)

    pg_g, pg_d = terrain(2)
    nb_terrain = max(len(pg_g), len(pg_d), 1 if (pg_g or pg_d or not blocs_art) else 0)
    if blocs_art:
        nb_terrain = min(nb_terrain, MAX_PAGES - 1)
        if nb_terrain != 1:
            pg_g, pg_d = terrain(nb_terrain + 1)
    else:
        nb_terrain = min(nb_terrain, MAX_PAGES)

    # pages « La presse en détail »
    pages_art, cur, h = [], [], 0
    limite = corps1 if nb_terrain == 0 else CORPS_MAX
    for b_ in blocs_art:
        if cur and h + b_.height + 30 > limite:
            pages_art.append(cur)
            cur, h, limite = [], 0, CORPS_MAX
        cur.append(b_)
        h += b_.height + 30
    if cur:
        pages_art.append(cur)
    pages_art = pages_art[: MAX_PAGES - nb_terrain]
    page_de = {id(b_): nb_terrain + 1 + n for n, page_ in enumerate(pages_art) for b_ in page_}
    for x, b_ in zip(articles, blocs_art):
        x["_place"] = id(b_) in page_de
        x["_page"] = page_de.get(id(b_))
    if blocs_art:
        pg_g, pg_d = terrain(nb_terrain + 1)
    total = max(1, nb_terrain + len(pages_art))
    images = []
    for i in range(total):
        num = i + 1
        top = top1 if num == 1 else _entete_suite(ed, num, total, "La presse en détail" if i >= nb_terrain else None)
        if i < nb_terrain:
            colg = pg_g[i] if i < len(pg_g) else []
            cold = pg_d[i] if i < len(pg_d) else []
            if not colg and cold and not pg_g:
                colg, cold = cold, []
        else:
            colg = [_titre(inner, "La presse en détail")]
            for k, b_ in enumerate(pages_art[i - nb_terrain]):
                if k:
                    colg.append(_separateur(inner))
                colg.append(b_)
            cold = []
        hg = sum(b.height for b in colg)
        hd = sum(b.height for b in cold)
        body_h = max(hg, hd, 1)
        H = top.height + body_h + 30 + 96
        page = Image.new("RGB", (W, H), FOND)
        page.paste(top, (0, 0))
        yb = top.height
        y = yb
        for b in colg:
            page.paste(b, (M, y), b)
            y += b.height
        if cold:
            y = yb
            for b in cold:
                page.paste(b, (M + lw + GUT, y), b)
                y += b.height
            if colg:
                vx = M + lw + GUT // 2
                ImageDraw.Draw(page).line([(vx, yb), (vx, yb + body_h)], fill=TRAIT, width=2)
        _pied(page, ed, num, total, suite=num < total)
        out = io.BytesIO()
        page.save(out, "JPEG", quality=90, optimize=True)
        images.append(out.getvalue())
    return images
