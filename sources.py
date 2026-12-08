"""
Collecte et vérification des infos de la scène e-sport Rocket League.

- Liquipedia (API gratuite LPDB, clé à demander) : résultats, programme, bilans, mercato.
  Ce sont des données tenues à jour par la communauté, avec sources : on les publie telles quelles.
- Médias (flux RSS gratuits) : une actu n'est publiée que si elle est confirmée,
  c'est-à-dire reprise par plusieurs médias fiables différents, ou publiée par un compte officiel.
  Les formulations de rumeur (« selon nos sources », « pourrait rejoindre »…) ne comptent pas.
"""

import calendar
import html
import os
import re
import time
import unicodedata
from datetime import datetime, timedelta, timezone

import feedparser
import requests

LP_API = "https://api.liquipedia.net/api/v3"
LP_KEY = os.environ.get("LIQUIPEDIA_API_KEY", "").strip()
USER_AGENT = "GazetteRL/1.0 (bot Discord communautaire ; https://github.com/EHPADTV)"


# --------------------------------------------------------------------------- Liquipedia

def _lp(datatype, conditions, order, limit=100):
    if not LP_KEY:
        return []
    r = requests.get(
        f"{LP_API}/{datatype}",
        params={"wiki": "rocketleague", "conditions": conditions, "order": order, "limit": limit},
        headers={"Authorization": f"Apikey {LP_KEY}", "User-Agent": USER_AGENT,
                 "Accept-Encoding": "gzip"},
        timeout=30,
    )
    r.raise_for_status()
    data = r.json()
    if data.get("error"):
        raise RuntimeError(f"Liquipedia : {data['error']}")
    time.sleep(2)  # on reste très en dessous des limites de l'API
    return data.get("result", [])


def _lp_date(s):
    return datetime.strptime(s[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=timezone.utc)


def _fmt(d):
    return d.strftime("%Y-%m-%d %H:%M:%S")


def _team(opp):
    tpl = opp.get("teamtemplate") or {}
    return (tpl.get("name") or opp.get("name") or "À déterminer").strip()


def _tier_ok(m, tier_max):
    try:
        return int(m.get("liquipediatier") or 9) <= tier_max
    except ValueError:
        return False


def _match(m):
    opps = m.get("match2opponents") or []
    if len(opps) < 2:
        return None
    a, b = opps[0], opps[1]

    def score(o):
        try:
            s = int(o.get("score"))
            return s if s >= 0 else None
        except (TypeError, ValueError):
            return None

    return {
        "id": m.get("match2id"),
        "date": _lp_date(m["date"]),
        "tournoi": m.get("tournament") or (m.get("parent") or "").replace("_", " "),
        "parent": m.get("parent") or m.get("pagename"),
        "tier": int(m.get("liquipediatier") or 9),
        "bo": int(m.get("bestof") or 0),
        "a": _team(a), "b": _team(b),
        "sa": score(a), "sb": score(b),
        "gagnant": str(m.get("winner") or ""),
        "forfait": any((o.get("status") or "").upper() == "FF" for o in (a, b)),
    }


def resultats(depuis, tier_max):
    rows = _lp("match", f"[[finished::1]] AND [[date::>{_fmt(depuis)}]]", "date DESC", 200)
    out = [_match(m) for m in rows if _tier_ok(m, tier_max)]
    return [m for m in out if m and m["gagnant"] in ("1", "2") and "À déterminer" not in (m["a"], m["b"])]


def programme(maintenant, heures, tier_max):
    fin = maintenant + timedelta(hours=heures)
    rows = _lp("match", f"[[finished::0]] AND [[date::>{_fmt(maintenant)}]] AND [[date::<{_fmt(fin)}]]",
               "date ASC", 100)
    out = [_match(m) for m in rows if _tier_ok(m, tier_max) and str(m.get("dateexact")) in ("1", "true", "True")]
    return [m for m in out if m]


def bilan(parent, nom):
    """Tableau V/D d'une compétition, calculé sur tous ses matchs terminés."""
    rows = _lp("match", f"[[parent::{parent}]] AND [[finished::1]]", "date ASC", 500)
    stats = {}
    for raw in rows:
        m = _match(raw)
        if not m or m["gagnant"] not in ("1", "2"):
            continue
        for cote, adv, mien, autre in (("1", m["b"], m["sa"], m["sb"]), ("2", m["a"], m["sb"], m["sa"])):
            equipe = m["a"] if cote == "1" else m["b"]
            s = stats.setdefault(equipe, {"equipe": equipe, "v": 0, "d": 0, "diff": 0})
            if m["gagnant"] == cote:
                s["v"] += 1
            else:
                s["d"] += 1
            if mien is not None and autre is not None:
                s["diff"] += mien - autre
    lignes = sorted(stats.values(), key=lambda s: (-s["v"], s["d"], -s["diff"], s["equipe"]))
    return {"tournoi": nom, "lignes": lignes}


def transferts(depuis):
    rows = _lp("transfer", f"[[date::>{_fmt(depuis)}]]", "date DESC", 50)
    out = []
    for t in rows:
        joueur = (t.get("player") or "").strip()
        if not joueur:
            continue
        roles = " ".join(filter(None, [t.get("role1"), t.get("role2")])).lower()
        out.append({
            "joueur": joueur,
            "de": (t.get("fromteam") or "").strip(),
            "vers": (t.get("toteam") or "").strip(),
            "role": "remplaçant" if "sub" in roles else ("inactif" if "inactive" in roles else
                     ("coach" if "coach" in roles else "")),
            "date": _lp_date(t["date"]) if t.get("date") else None,
        })
    return out


# --------------------------------------------------------------------------- Médias

STOP = set("""le la les un une des de du d l et en au aux pour par sur avec dans est sont a ont
qui que quoi ce cette ces son sa ses leur leurs plus pas ne se s y il elle ils elles nous vous on
the a an of to in on for and with at by from is are be was were has have its it as after before
vs versus que rocket league rlcs esports esport e-sport team equipe season saison split major
world championship championnat mondial open 2025 2026 2027 new nouveau nouvelle news""".split())

RUMEUR = re.compile(
    r"\[?sources?\]?|selon nos (informations|sources)|d'apr[eè]s nos|rumeur|rumou?r|reportedly|"
    r"expected to|set to (join|sign|leave|part)|in talks|en discussion|pourrait|serait|devrait|"
    r"could|might|leak|fuite|tryout|en essai|linked to|close to (joining|signing)", re.I)


def _norm(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s)


def _mots(titre):
    return {w for w in _norm(titre).split() if len(w) >= 3 and w not in STOP}


def _nettoie(t):
    t = re.sub(r"<[^>]+>", " ", t or "")
    return re.sub(r"\s+", " ", html.unescape(t)).strip()


def _publie(e):
    t = e.get("published_parsed") or e.get("updated_parsed")
    return datetime.fromtimestamp(calendar.timegm(t), tz=timezone.utc) if t else None


def _media_fiable(nom, fiables):
    n = _norm(nom).strip()
    return next((f for f in fiables if _norm(f).strip() and (_norm(f).strip() == n or n.startswith(_norm(f).strip()))), None)


def lire_medias(cfg, depuis):
    """Lit les flux et renvoie une liste d'articles {titre, lien, media, officiel, rumeur, date}."""
    fiables = cfg["medias"]["medias_fiables"]
    articles = []

    def ajoute(flux, officiel):
        parsed = feedparser.parse(flux["url"], agent=USER_AGENT)
        if not parsed.entries:
            print(f"Attention : rien lu sur {flux['nom']}")
        for e in parsed.entries:
            date = _publie(e)
            if date and date < depuis:
                continue
            titre = _nettoie(e.get("title"))
            media = flux["nom"]
            src = e.get("source") or {}
            if src.get("title"):                     # agrégateur type Google Actus
                media = src["title"].strip()
                titre = re.sub(r"\s+[-–—]\s+" + re.escape(media) + r"$", "", titre)
            if not officiel:
                media = _media_fiable(media, fiables)
                if not media:
                    continue                          # média inconnu : ignoré
            if not titre:
                continue
            resume = _nettoie(e.get("summary"))
            if resume.lower().startswith(titre.lower()[:40]) or len(resume) < 60:
                resume = ""                           # les agrégateurs répètent juste le titre
            articles.append({
                "titre": titre, "lien": e.get("link"), "resume": resume[:600], "media": media, "officiel": officiel,
                "rumeur": bool(RUMEUR.search(titre)) and not officiel, "date": date,
                "mots": _mots(titre),
            })

    for f in cfg["medias"]["flux"]:
        ajoute(f, False)
    for f in cfg.get("comptes_officiels", {}).get("flux", []):
        ajoute(f, True)
    return articles


def _meme_sujet(a, b):
    commun = a["mots"] & b["mots"]
    if len(commun) >= 3:
        return True
    union = a["mots"] | b["mots"]
    return len(commun) >= 2 and len(commun) / max(1, len(union)) >= 0.3


def verifier(articles, sources_minimum, transferts_lp=()):
    """
    Regroupe les articles qui parlent du même sujet, puis classe chaque sujet :
    - « confirmé » : compte officiel, ou au moins `sources_minimum` médias fiables différents
      qui l'annoncent sans formulation de rumeur (ou transfert déjà validé sur Liquipedia) ;
    - « rumeur » : tout le reste.
    """
    groupes = []
    for art in sorted(articles, key=lambda a: a["date"] or datetime.min.replace(tzinfo=timezone.utc)):
        for g in groupes:
            if any(_meme_sujet(art, x) for x in g):
                g.append(art)
                break
        else:
            groupes.append([art])

    joueurs_lp = {_norm(t["joueur"]).strip() for t in transferts_lp}
    sujets = []
    for g in groupes:
        officiels = [a for a in g if a["officiel"]]
        affirmatifs = [a for a in g if not a["rumeur"]]
        medias = sorted({a["media"] for a in affirmatifs if not a["officiel"]})
        valide_lp = any(j and j in a["mots"] for a in g for j in joueurs_lp)
        confirme = bool(officiels) or len(medias) >= sources_minimum or (valide_lp and affirmatifs)
        # le titre affiché : de préférence un titre officiel, sinon un titre en français, affirmatif
        candidats = officiels or affirmatifs or g
        principal = max(candidats, key=lambda a: (_semble_fr(a["titre"]), a["date"] or datetime.min.replace(tzinfo=timezone.utc)))
        sujets.append({
            "titre": principal["titre"], "lien": principal["lien"],
            "resume": next((a["resume"] for a in [principal] + g if a.get("resume")), ""),
            "liens": [(a["media"], a["lien"]) for a in g if not a["rumeur"] or not confirme][:4],
            "medias": sorted({a["media"] for a in g}),
            "officiel": officiels[0]["media"] if officiels else None,
            "nb_sources": len({a["media"] for a in g}),
            "confirme": confirme, "liquipedia": valide_lp,
            "date": max((a["date"] for a in g if a["date"]), default=None),
            "ids": [a["lien"] for a in g],
        })
    sujets.sort(key=lambda s: (s["confirme"], bool(s["officiel"]), s["nb_sources"],
                               s["date"] or datetime.min.replace(tzinfo=timezone.utc)), reverse=True)
    return sujets


def _semble_fr(t):
    t = " " + _norm(t) + " "
    return sum(t.count(f" {w} ") for w in ("le", "la", "les", "des", "du", "et", "une", "face", "pour", "avec"))


EQUIPES_CONNUES = ["Karmine Corp", "Gentle Mates", "Team Vitality", "Vitality", "G2 Esports",
                   "Team Falcons", "Falcons", "NRG", "Gen.G", "Geekay Esports", "Spacestation Gaming",
                   "FURIA", "Complexity", "Dignitas", "M80", "Shopify Rebellion", "Twisted Minds",
                   "Team BDS", "Moist Esports", "Team Secret", "Ninjas in Pyjamas", "Team Liquid"]


def traduire(texte, noms_proteges=()):
    """
    Traduit un titre anglais en français (service gratuit). Les noms d'équipes sont protégés
    pour ne pas être traduits (« Gentle Mates » doit rester « Gentle Mates »).
    En cas d'échec, on garde le titre d'origine.
    """
    if _semble_fr(texte) >= (1 if len(texte) < 200 else 3):
        return texte
    texte = texte[:4800]
    noms = sorted(set(EQUIPES_CONNUES) | set(noms_proteges), key=len, reverse=True)
    gardes = {}
    t = texte
    for i, nom in enumerate(noms):
        if nom and re.search(re.escape(nom), t, re.I):
            cle = f"X{i}Q"
            t = re.sub(re.escape(nom), cle, t, flags=re.I)
            gardes[cle] = nom
    try:
        from deep_translator import GoogleTranslator
        trad = GoogleTranslator(source="en", target="fr").translate(t) or t
    except Exception:
        return texte
    for cle, nom in gardes.items():
        trad = re.sub(cle, nom, trad, flags=re.I)
    return trad if not re.search(r"X\d+Q", trad) else texte


# --------------------------------------------------------------------------- Articles en détail

def _vraie_adresse(lien):
    """Les liens Google Actus sont des redirections : on retrouve l'adresse de l'article."""
    if "news.google.com" not in (lien or ""):
        return lien
    try:
        from googlenewsdecoder import gnewsdecoder
        r = gnewsdecoder(lien, interval=1)
        return r.get("decoded_url") if r.get("success") else None
    except Exception:
        return None


def _phrases(texte, maxi):
    """Garde le début du texte en phrases entières, sans dépasser `maxi` caractères."""
    morceaux = re.split(r"(?<=[.!?…»])\s+", texte)
    out = ""
    for p in morceaux:
        if len(out) + len(p) + 1 > maxi:
            break
        out = (out + " " + p).strip()
    return out or texte[:maxi].rsplit(" ", 1)[0] + "…"


def lire_article(lien):
    """Va chercher l'article lui-même : son texte (début) et sa photo. Rien n'est inventé."""
    url = _vraie_adresse(lien)
    if not url:
        return None
    try:
        r = requests.get(url, timeout=15, headers={"User-Agent": "Mozilla/5.0 (compatible; GazetteRL/1.0)",
                                                  "Accept-Language": "fr,en;q=0.8"})
        r.raise_for_status()
        page = r.text
    except Exception:
        return None
    texte = ""
    try:
        import trafilatura
        texte = trafilatura.extract(page, url=url, include_comments=False, include_tables=False,
                                    favor_precision=True) or ""
    except Exception:
        pass
    paragraphes = [p.strip() for p in texte.split("\n") if len(p.strip()) > 60]
    image = None
    m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', page) or \
        re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', page)
    if m:
        image = html.unescape(m.group(1))
    if not paragraphes:
        m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:)?description["\'][^>]+content=["\']([^"\']+)', page)
        if m:
            paragraphes = [html.unescape(m.group(1))]
    if not paragraphes:
        return None
    return {"url": url, "paragraphes": paragraphes, "image": image}


def developper(sujet, noms, maxi=900):
    """
    Prépare la version détaillée d'une actu confirmée : le début de l'article
    (en français de préférence, sinon traduit) et sa photo.
    """
    lus = []
    for media, lien in sujet.get("liens", [])[:3]:
        a = lire_article(lien)
        if a:
            a["media"] = media
            lus.append(a)
            if _semble_fr(" ".join(a["paragraphes"][:2])) >= 2:
                break                                   # un article en français suffit
    if not lus:
        sujet["detail"] = [sujet["resume"]] if sujet.get("resume") else []
        sujet["image"] = None
        return sujet
    best = max(lus, key=lambda a: (_semble_fr(" ".join(a["paragraphes"][:2])) >= 2, len(" ".join(a["paragraphes"]))))
    texte = _phrases(" ".join(best["paragraphes"]), maxi)
    if _semble_fr(texte) < 2:
        texte = traduire(texte, noms)
    # on recoupe le texte en 2 ou 3 paragraphes lisibles
    phrases = re.split(r"(?<=[.!?…»])\s+", texte)
    paras, cur = [], ""
    for p in phrases:
        cur = (cur + " " + p).strip()
        if len(cur) > 260:
            paras.append(cur)
            cur = ""
    if cur:
        paras.append(cur)
    sujet["detail"] = paras[:4]
    sujet["image"] = next((a["image"] for a in [best] + lus if a.get("image")), None)
    sujet["source_detail"] = best["media"]
    sujet["lien"] = best["url"] or sujet["lien"]
    return sujet
