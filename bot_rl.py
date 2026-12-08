"""
La Gazette RL : publie sur Discord une gazette de la scène e-sport Rocket League
aux heures choisies (config.json → gazette.heures_editions).

Secrets (GitHub → Settings → Secrets and variables → Actions) :
- DISCORD_WEBHOOK_RL   : adresse du webhook du salon Discord
- LIQUIPEDIA_API_KEY   : clé gratuite de l'API Liquipedia (résultats, tableaux, mercato)

Variables d'environnement utiles :
- FORCER=1   : publie tout de suite, sans attendre l'heure d'édition (bandeau « TEST »)
- DRY_RUN=1  : ne publie rien, enregistre juste l'image dans apercu.jpg
"""

import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from urllib.parse import quote
from zoneinfo import ZoneInfo

import requests

import gazette_rl
import sources

ICI = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(ICI, "config.json")
ETAT = os.path.join(ICI, "state.json")
WEBHOOK = os.environ.get("DISCORD_WEBHOOK_RL", "").strip()
DRY_RUN = os.environ.get("DRY_RUN") == "1"
FORCER = os.environ.get("FORCER") == "1"
LP_PAGE = "https://liquipedia.net/rocketleague/"


def charge(path, defaut):
    if not os.path.exists(path):
        return defaut
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def sauve_etat(etat):
    etat["vus"] = etat.get("vus", [])[-3000:]
    with open(ETAT, "w", encoding="utf-8") as f:
        json.dump(etat, f, ensure_ascii=False, indent=1)


def creneau(local, heures):
    """Renvoie « 2026-12-08 19h » si on est dans l'heure d'une édition (GitHub peut être en retard)."""
    for h in heures:
        if local.hour in (h, (h + 1) % 24):
            jour = local if local.hour == h else local - timedelta(hours=1)
            return f"{jour:%Y-%m-%d} {h:02d}h"
    return None


def nom_edition(heure, g):
    noms = {int(k): v for k, v in g.get("noms_editions", {}).items()}
    return noms.get(heure, f"Édition de {heure} h")


def prochaine_edition(local, heures):
    apres = [h for h in sorted(heures) if h > local.hour]
    return apres[0] if apres else sorted(heures)[0]


def heure_fr(dt, tz):
    l = dt.astimezone(tz)
    return f"{l.hour:02d} h {l.minute:02d}"


# ----------------------------------------------------------------- titres écrits à partir des scores

def titre_match(m):
    g, p = (m["a"], m["b"]) if m["gagnant"] == "1" else (m["b"], m["a"])
    sg, sp = (m["sa"], m["sb"]) if m["gagnant"] == "1" else (m["sb"], m["sa"])
    if m["forfait"]:
        return f"{g} l'emporte par forfait face à {p}"
    if sg is None or sp is None:
        return f"{g} s'impose face à {p}"
    if sp == 0 and sg >= 3:
        return f"{g} balaie {p} ({sg}-{sp})"
    if sg - sp == 1 and sg >= 3:
        return f"{g} arrache la victoire face à {p} ({sg}-{sp})"
    return f"{g} s'impose face à {p} ({sg}-{sp})"


def poids(m, suivies):
    p = (10 - m["tier"]) * 10
    p += 15 if (m["a"] in suivies or m["b"] in suivies) else 0
    p += m["bo"]
    return p


def choisir_une(resultats, presse, suivies):
    if resultats:
        top = max(resultats, key=lambda m: poids(m, suivies))
    else:
        top = None
    if presse and (not top or presse[0]["officiel"] or presse[0]["nb_sources"] >= 3 or top["tier"] > 1):
        s = presse[0]
        return {"kicker": (f"Officiel · {s['officiel']}" if s["officiel"] else "Confirmé par plusieurs médias"),
                "titre": s["titre"], "chapo": s.get("resume", "")[:220]}
    if top:
        chapo = f"Score final de la rencontre, disputée en BO{top['bo']}." if top["bo"] else ""
        return {"kicker": top["tournoi"], "titre": titre_match(top), "chapo": chapo}
    return None


# ----------------------------------------------------------------- Discord

def envoie(payload, images=None):
    images = images or []
    if DRY_RUN:
        print("[DRY RUN]", json.dumps(payload, ensure_ascii=False, default=str)[:1500])
        for i, img in enumerate(images):
            nom = "apercu.jpg" if i == 0 else f"apercu-page{i + 1}.jpg"
            with open(os.path.join(ICI, nom), "wb") as f:
                f.write(img)
        return
    for _ in range(5):
        if images:
            fichiers = {f"files[{i}]": (f"gazette-rl-page{i + 1}.jpg", img, "image/jpeg")
                        for i, img in enumerate(images)}
            r = requests.post(WEBHOOK, data={"payload_json": json.dumps(payload)},
                              files=fichiers, timeout=90)
        else:
            r = requests.post(WEBHOOK, json=payload, timeout=30)
        if r.status_code == 429:
            time.sleep(float(r.json().get("retry_after", 2)) + 0.5)
            continue
        if r.status_code >= 400:
            print("Discord a répondu :", r.status_code, r.text[:500])
        r.raise_for_status()
        time.sleep(1.2)
        return
    raise RuntimeError("Discord limite trop les envois, on réessaiera à la prochaine édition")


def embeds_liens(ed, cfg):
    """Les liens cliquables sous l'image : un encart par grosse info, puis un sommaire."""
    bleu, orange, encre = 0x1F6F66, 0xE03A3E, 0x16524B
    encarts = []
    for s in ed["presse"]:
        e = {"title": s["titre"][:256], "url": s["lien"], "color": bleu}
        if s.get("image"):
            e["thumbnail"] = {"url": s["image"]}
        desc = []
        if s.get("detail"):
            desc.append(s["detail"][0][:600])
        elif s.get("resume"):
            desc.append(s["resume"][:600])
        verif = f"✅ Officiel · {s['officiel']}" if s["officiel"] else (
            "✅ Transfert confirmé par Liquipedia" if s["liquipedia"] and s["nb_sources"] < 2
            else f"✅ Confirmé par {s['nb_sources']} médias")
        desc.append(verif)
        vus, autres = set(), []
        for media, lien in s.get("liens", []):
            if media not in vus and lien:
                vus.add(media)
                autres.append(f"[{media}]({lien})")
        if autres:
            desc.append("Lire chez : " + " · ".join(autres))
        e["description"] = "\n\n".join(desc)[:4000]
        encarts.append(e)

    lignes = []
    tournois = {}
    for tournoi, matchs in ed["resultats"]:
        tournois[tournoi] = matchs[0]["parent"]
    for b in ed["tableaux"]:
        tournois.setdefault(b["tournoi"], b["parent"])
    for m in ed["programme"]:
        tournois.setdefault(m["tournoi"], m["parent"])
    if tournois:
        lignes.append("**🏆 Compétitions (scores, tableaux complets, streams)**")
        for nom, parent in list(tournois.items())[:8]:
            if parent:
                lignes.append(f"• [{nom}]({LP_PAGE}{quote(parent)})")
    if ed["mercato"]:
        lignes.append("\n**🔁 Mercato**")
        lignes.append(f"• [Tous les transferts sur Liquipedia]({LP_PAGE}Transfers)")
        for t in ed["mercato"][:6]:
            lignes.append(f"• [{t['joueur']}]({LP_PAGE}{quote(t['joueur'].replace(' ', '_'))}) : "
                          f"{t['de'] or 'sans équipe'} → {t['vers'] or 'libre'}")
    if ed.get("rumeurs"):
        lignes.append("\n**⚠️ Rumeurs (non confirmées)**")
        for s in ed["rumeurs"]:
            lignes.append(f"• [{s['titre'][:120]}]({s['lien']})")
    sommaire = None
    if lignes:
        sommaire = {"title": "Pour aller plus loin", "color": encre, "description": "\n".join(lignes)[:4000],
                    "footer": {"text": "Scores et mercato : Liquipedia (CC BY-SA)"}}
    return encarts, sommaire


def publier(ed, images, cfg):
    g = cfg["gazette"]
    base = {"allowed_mentions": {"parse": []}}
    if g.get("nom_webhook"):
        base["username"] = g["nom_webhook"]
    if g.get("avatar_url"):
        base["avatar_url"] = g["avatar_url"]
    encarts, sommaire = embeds_liens(ed, cfg)
    premier = dict(base, content=f"📰 **{g['titre']}** · {ed['label']}")
    if sommaire:
        premier["embeds"] = [sommaire]
    envoie(premier, images)
    for i in range(0, len(encarts), 10):
        envoie(dict(base, embeds=encarts[i:i + 10]))


# ----------------------------------------------------------------- programme principal

def main():
    cfg = charge(CONFIG, None)
    if not cfg:
        sys.exit("Erreur : config.json introuvable.")
    if not WEBHOOK and not DRY_RUN:
        sys.exit("Erreur : le secret DISCORD_WEBHOOK_RL n'est pas défini.")
    if not sources.LP_KEY:
        print("Attention : pas de clé LIQUIPEDIA_API_KEY, la gazette n'aura que les actus des médias.")

    g, lp, ver = cfg["gazette"], cfg["liquipedia"], cfg["verification"]
    tz = ZoneInfo(g.get("fuseau", "Europe/Paris"))
    now = datetime.now(timezone.utc)
    local = now.astimezone(tz)
    etat = charge(ETAT, {"numero": 0, "dernier_creneau": None, "derniere_edition": None, "vus": []})

    slot = creneau(local, g["heures_editions"])
    if not FORCER and (not slot or slot == etat.get("dernier_creneau")):
        flash(cfg, etat, now, tz)
        return

    depuis = (datetime.fromisoformat(etat["derniere_edition"]) if etat.get("derniere_edition")
              else now - timedelta(hours=24))
    depuis = max(depuis, now - timedelta(hours=48))
    suivies = cfg.get("equipes_suivies", [])

    # Liquipedia
    res, prog, transf, tableaux = [], [], [], []
    try:
        res = sources.resultats(depuis, lp["tiers_max"])
        prog = sources.programme(now, lp["programme_heures"], lp["tiers_max"])
        transf = sources.transferts(depuis)
        # bilans des compétitions les plus importantes du moment
        actifs = {}
        for m in sorted(res + prog, key=lambda m: m["tier"]):
            actifs.setdefault(m["parent"], m["tournoi"])
        for parent, nom in list(actifs.items())[: lp["max_tableaux"]]:
            b = sources.bilan(parent, nom)
            if len(b["lignes"]) >= 3:
                b["parent"] = parent
                tableaux.append(b)
    except Exception as e:
        print(f"Attention : Liquipedia indisponible ({e}). On continue avec les médias.")

    # Médias, vérification et recoupement
    vus = set(etat.get("vus", []))
    articles = [a for a in sources.lire_medias(cfg, depuis) if a["lien"] not in vus]
    sujets = sources.verifier(articles, ver["sources_minimum"], transf)
    noms = {m["a"] for m in res + prog} | {m["b"] for m in res + prog} | set(suivies)
    presse = [s for s in sujets if s["confirme"]][: ver["max_articles"]]
    rumeurs = [s for s in sujets if not s["confirme"]][:4] if ver.get("afficher_rumeurs") else []
    for s in presse + rumeurs:
        s["titre"] = sources.traduire(s["titre"], noms)
        if s.get("resume"):
            s["resume"] = sources.traduire(s["resume"], noms)
    # la page « La presse en détail » : on va lire chaque article confirmé
    for s in presse[: ver.get("articles_detailles", 6)]:
        try:
            sources.developper(s, noms)
        except Exception as e:
            print(f"Attention : article non récupéré ({e})")

    # Mise en forme
    res.sort(key=lambda m: (-poids(m, suivies), m["date"]))
    res = res[: lp["max_resultats"]]
    groupes = {}
    for m in res:
        groupes.setdefault(m["tournoi"], []).append(m)
    for m in prog:
        m["heure"] = heure_fr(m["date"], tz)
    vides = not (res or prog or transf or presse)
    if vides and not g.get("publier_si_vide") and not FORCER:
        print("Rien de neuf sur la scène : pas d'édition cette fois.")
        etat["dernier_creneau"] = slot
        sauve_etat(etat)
        return

    numero = etat.get("numero", 0) + (0 if FORCER else 1)
    prochaine = prochaine_edition(local, g["heures_editions"])
    ed = {
        "numero": numero if not FORCER else f"{numero + 1} (essai)",
        "maintenant": local,
        "nom_edition": nom_edition(local.hour, g),
        "label": nom_edition(local.hour, g),
        "titre": g["titre"], "sous_titre": g["sous_titre"], "bandeau": g["bandeau"],
        "carte_gauche": ["Au sommaire", f"{len(res)} résultat{'s' if len(res) > 1 else ''}",
                         f"{len(prog)} match{'s' if len(prog) > 1 else ''} à venir"],
        "carte_droite": ["Prochaine édition", f"à {prochaine} h",
                         "+ flashs en direct" if cfg.get("flash", {}).get("actif") else ""],
        "pied": g["pied"].replace("{prochaine}", str(prochaine)),
        "une": choisir_une(res, presse, suivies),
        "resultats": list(groupes.items()),
        "tableaux": tableaux,
        "programme": prog[: lp["max_programme"]],
        "mercato": transf[: lp["max_transferts"]],
        "presse": presse, "rumeurs": rumeurs, "suivies": suivies,
    }
    ed["carte_droite"] = [c for c in ed["carte_droite"] if c]
    images = gazette_rl.render(ed)
    ed["label"] = ("🧪 Essai · " if FORCER else "") + ed["label"]
    if len(images) > 1:
        ed["label"] += f" · {len(images)} pages"
    publier(ed, images, cfg)

    if not FORCER and not DRY_RUN:
        etat["numero"] = numero
        etat["dernier_creneau"] = slot
        etat["derniere_edition"] = now.isoformat()
        etat["dernier_flash"] = now.isoformat()
        etat["vus"] = etat.get("vus", []) + [l for s in sujets if s["confirme"] for l in s["ids"]]
        etat["flash_vus"] = (etat.get("flash_vus", []) + [m["id"] for m in res]
                             + [l for s in sujets if s["confirme"] for l in s["ids"]])[-3000:]
        sauve_etat(etat)
    print(f"Gazette publiée : {len(res)} résultats, {len(prog)} matchs à venir, "
          f"{len(transf)} transferts, {len(presse)} actus confirmées "
          f"({sum(not s['confirme'] for s in sujets)} non confirmées écartées).")


# ----------------------------------------------------------------- flashs entre deux éditions

def flash(cfg, etat, now, tz):
    """
    Entre deux éditions : publie tout de suite les infos fraîches importantes
    (actus confirmées, résultats des équipes suivies et des grosses compétitions).
    """
    fl = cfg.get("flash", {})
    if not fl.get("actif"):
        return
    depuis = datetime.fromisoformat(etat["dernier_flash"]) if etat.get("dernier_flash") else now - timedelta(hours=2)
    depuis = max(depuis - timedelta(minutes=30), now - timedelta(hours=12))
    deja = set(etat.get("flash_vus", [])) | set(etat.get("vus", []))
    suivies = cfg.get("equipes_suivies", [])
    embeds, nouveaux = [], []

    res, transf = [], []
    try:
        res = [m for m in sources.resultats(depuis, cfg["liquipedia"]["tiers_max"])
               if m["id"] not in deja and (m["tier"] <= fl.get("tiers_max", 1) or m["a"] in suivies or m["b"] in suivies)]
        transf = sources.transferts(depuis)
    except Exception as e:
        print(f"Attention : Liquipedia indisponible ({e}).")
    for m in sorted(res, key=lambda m: m["date"]):
        e = {"title": "⚡ " + titre_match(m), "color": 0x1F6F66,
             "description": f"🏆 {m['tournoi']}" + (f" · BO{m['bo']}" if m["bo"] else ""),
             "timestamp": m["date"].isoformat()}
        if m["parent"]:
            e["url"] = LP_PAGE + quote(m["parent"])
        embeds.append(e)
        nouveaux.append(m["id"])

    articles = [a for a in sources.lire_medias(cfg, depuis) if a["lien"] not in deja]
    sujets = [s for s in sources.verifier(articles, cfg["verification"]["sources_minimum"], transf) if s["confirme"]]
    noms = {m["a"] for m in res} | {m["b"] for m in res} | set(suivies)
    for s in sujets[: fl.get("max_actus", 3)]:
        titre = sources.traduire(s["titre"], noms)
        verif = f"✅ Officiel · {s['officiel']}" if s["officiel"] else f"✅ Confirmé par {s['nb_sources']} médias"
        liens = " · ".join(f"[{m}]({l})" for m, l in dict(s.get("liens", [])).items() if l)
        resume = sources.traduire(s["resume"], noms) if s.get("resume") else ""
        embeds.append({"title": "🚨 " + titre[:250], "url": s["lien"], "color": 0xE03A3E,
                       "description": "\n\n".join(filter(None, [resume[:500], verif, liens and "Lire chez : " + liens]))[:4000]})
        nouveaux += s["ids"]

    etat["dernier_flash"] = now.isoformat()
    if not embeds:
        print("Flash : rien de neuf de confirmé.")
    else:
        g = cfg["gazette"]
        base = {"allowed_mentions": {"parse": []}, "username": g.get("nom_webhook") or g["titre"]}
        if g.get("avatar_url"):
            base["avatar_url"] = g["avatar_url"]
        envoie(dict(base, content=f"**{g.get('nom_flash', 'FLASH SPÉCIAL')}**", embeds=embeds[:10]))
        etat["flash_vus"] = (etat.get("flash_vus", []) + nouveaux)[-3000:]
        print(f"Flash publié : {len(embeds)} info(s).")
    if not DRY_RUN:
        sauve_etat(etat)


if __name__ == "__main__":
    main()
