"""Réservation de salles : application d'exemple à déployer avec la PaaS Proxmox."""
import os
import platform
import socket
import sqlite3
from contextlib import closing
from datetime import date, timedelta
from pathlib import Path

from flask import Flask, jsonify, redirect, render_template, request, url_for

DB = Path(os.getenv("DB_FILE", Path(__file__).resolve().parent / "reservations.db"))

SALLES = {
    "a101": {"nom": "A101", "detail": "Cours, 40 places"},
    "a204": {"nom": "A204", "detail": "Cours, 30 places"},
    "b012": {"nom": "B012", "detail": "Labo réseau, 20 postes"},
    "b015": {"nom": "B015", "detail": "Labo info, 24 postes"},
    "amphi": {"nom": "Amphi", "detail": "Conférence, 180 places"},
}
CRENEAUX = ["08:30", "10:15", "13:00", "14:45", "16:30"]
JOURS = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
MOIS = ["janvier", "février", "mars", "avril", "mai", "juin", "juillet",
        "août", "septembre", "octobre", "novembre", "décembre"]

app = Flask(__name__)


def connect():
    con = sqlite3.connect(DB, timeout=10)
    con.row_factory = sqlite3.Row
    return con


# UNIQUE : c'est la base qui empêche deux réservations simultanées du même créneau,
# même avec plusieurs processus Gunicorn.
with closing(connect()) as _con, _con:
    _con.execute("""CREATE TABLE IF NOT EXISTS reservations (
        id INTEGER PRIMARY KEY, salle TEXT NOT NULL, jour TEXT NOT NULL,
        creneau TEXT NOT NULL, nom TEXT NOT NULL, motif TEXT NOT NULL,
        UNIQUE (salle, jour, creneau))""")


def lire_jour(valeur):
    try:
        jour = date.fromisoformat(valeur or "")
        # Marge pour que les liens jour précédent / suivant restent valides
        return jour if 2000 <= jour.year <= 2100 else date.today()
    except ValueError:
        return date.today()


def serveur():
    """Machine qui répond : change selon le conteneur créé par la PaaS."""
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("192.0.2.1", 80))  # UDP : aucun paquet n'est envoyé
            ip = s.getsockname()[0]
    except OSError:
        ip = "inconnue"
    try:
        systeme = platform.freedesktop_os_release()["PRETTY_NAME"]
    except (OSError, KeyError):
        systeme = f"{platform.system()} {platform.release()}"
    return {"machine": socket.gethostname(), "ip": ip, "systeme": systeme,
            "python": platform.python_version(), "processus": os.getpid()}


def page(jour, salle=None, creneau=None, erreur=None, saisie=None, code=200):
    with closing(connect()) as con:
        lignes = con.execute("SELECT * FROM reservations WHERE jour = ?", (jour.isoformat(),)).fetchall()
    prises = {(r["salle"], r["creneau"]): r for r in lignes}
    choix = (salle, creneau) if salle in SALLES and creneau in CRENEAUX else None
    return render_template(
        "index.html", salles=SALLES, creneaux=CRENEAUX, prises=prises, choix=choix,
        occupee=prises.get(choix), erreur=erreur, saisie=saisie or {}, jour=jour,
        titre_jour=f"{JOURS[jour.weekday()]} {jour.day} {MOIS[jour.month - 1]} {jour.year}",
        veille=jour - timedelta(days=1), lendemain=jour + timedelta(days=1),
        libres=len(SALLES) * len(CRENEAUX) - len(prises), serveur=serveur()), code


@app.get("/")
def index():
    return page(lire_jour(request.args.get("jour")), request.args.get("salle"), request.args.get("creneau"))


@app.post("/reserver")
def reserver():
    f = request.form
    jour, salle, creneau = lire_jour(f.get("jour")), f.get("salle"), f.get("creneau")
    nom, motif = f.get("nom", "").strip(), f.get("motif", "").strip()
    if salle not in SALLES or creneau not in CRENEAUX:
        return page(jour, erreur="Choisissez une salle et un créneau dans le planning.", code=400)
    if not (1 <= len(nom) <= 40 and 1 <= len(motif) <= 60):
        return page(jour, salle, creneau, "Indiquez un nom (40 caractères max.) et un motif (60 max.).", f, 400)
    try:
        with closing(connect()) as con, con:
            con.execute("INSERT INTO reservations (salle, jour, creneau, nom, motif) VALUES (?,?,?,?,?)",
                        (salle, jour.isoformat(), creneau, nom, motif))
    except sqlite3.IntegrityError:
        return page(jour, salle, creneau, "Ce créneau est déjà réservé. Choisissez-en un autre.", code=409)
    return redirect(url_for("index", jour=jour, salle=salle, creneau=creneau), 303)


@app.post("/annuler/<int:rid>")
def annuler(rid):
    with closing(connect()) as con, con:
        con.execute("DELETE FROM reservations WHERE id = ?", (rid,))
    return redirect(url_for("index", jour=lire_jour(request.form.get("jour"))), 303)


@app.get("/api/serveur")
def api_serveur():
    return jsonify(serveur())


if __name__ == "__main__":
    app.run(port=int(os.getenv("PORT", "5070")))
