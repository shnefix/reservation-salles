# Réservation de salles

Application d'exemple (Flask + SQLite) à déployer avec la PaaS Proxmox.

## Lancer en local

```powershell
python -m venv venv
.\venv\Scripts\pip install -r requirements.txt
.\venv\Scripts\python app.py
```

Puis ouvrir http://localhost:5070

## Déployer avec la PaaS

Le contenu de ce dossier doit être à la racine d'un dépôt GitHub **public**, branche `main`.
Dans le formulaire : nom `reservation-salles`, framework **Flask**, **Conteneur LXC**, taille **Small**.

## À montrer

1. En bas de page, « Serveur qui répond » affiche le nom et l'IP du conteneur créé par Terraform.
2. Réserver un créneau, puis recharger : la réservation est enregistrée dans SQLite.
3. Ouvrir le même créneau libre dans deux onglets et réserver dans les deux : le second est refusé.
4. Redémarrer le conteneur dans Proxmox : systemd relance l'application, les réservations sont conservées.

## Limites

Pas de comptes utilisateurs : tout visiteur peut annuler une réservation.
La base est dans le conteneur : supprimer ou redéployer l'application efface les réservations.
