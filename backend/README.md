Développement & tests (backend)

Exemples utiles:

Créer un environnement et installer les dépendances:

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

Exécuter les tests unitaires:

```bash
python manage.py test
```

Vérifications rapides (CI local):

```bash
python manage.py check
python -m py_compile agroshop/apps/paiements/service.py
```

Fichiers ajoutés pour fiabilité:
- `agroshop/apps/paiements/tests/test_paiements_flow.py`: tests pour initiation webhook → payout → transfert (mock).
- `agroshop/apps/paiements/models.py`: nouveau modèle `AuditEntry` pour historique métier.
- `agroshop/utils/json_logging.py` + `LOGGING` dans `settings/base.py` pour logs structurés.
- `.github/workflows/ci.yml`: pipeline CI minimal.

Sauvegarde & restauration (recommandation rapide)

- Backup PostgreSQL (recommandé en production) — utiliser `pg_dump` sur un cron ou job orchestré:

```bash
# dump compressé journalier
PGPASSWORD="$DB_PASSWORD" pg_dump -h $DB_HOST -U $DB_USER $DB_NAME | gzip > /backups/agroshop_db_$(date +%F).sql.gz
```

- Restaurer:

```bash
gunzip -c /backups/agroshop_db_2026-06-01.sql.gz | PGPASSWORD="$DB_PASSWORD" psql -h $DB_HOST -U $DB_USER $DB_NAME
```

- S3/Cloud archive: poussez les dumps vers un bucket S3 avec chiffrement côté serveur et rotation (retention 30 jours), ou utilisez les snapshots gérés.
- Vérifiez les migrations dans CI: exécuter `python manage.py migrate --check` sur le pipeline de déploiement.
- Test de restauration: automatiser un restore sur un environnement staging hebdomadaire pour valider la procédure.
