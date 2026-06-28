Étapes recommandées pour purger les secrets committés
====================================================

1) Supprimer le fichier `.env` du repo (déjà fait localement).

2) Purger l'historique Git pour retirer les valeurs sensibles (BFG ou git filter-repo).

Exemple avec BFG (prérequis : Java + BFG jar) :

```bash
# 1. Faire une sauvegarde
git clone --mirror git@your-repo:org/repo.git repo-mirror.git
cd repo-mirror.git

# 2. Supprimer toutes les occurrences du fichier .env
bfg --delete-files .env

# 3. Forcer la réécriture
git reflog expire --expire=now --all && git gc --prune=now --aggressive
git push --force
```

Exemple avec git filter-repo (recommandé) :

```bash
git clone --mirror git@your-repo:org/repo.git
cd repo.git
git filter-repo --invert-paths --paths backend/.env
git push --force
```

3) Révoquer et régénérer toutes les clés exposées dans le `.env` (AWS, ORANGE, WAVE, MOOV, SENTRY, DB...). Mettre à jour les secrets dans votre coffre (HashiCorp Vault, AWS Secrets Manager, GitHub Secrets, etc.).

4) Informer l'équipe et monitorer l'usage des clés régénérées pour détecter toute utilisation anormale.

5) Après purge, supprimer les clones locaux compromis et cloner de nouveau le dépôt.
