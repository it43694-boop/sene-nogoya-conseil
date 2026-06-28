Agroshop — Déploiement minimal

1) Préparer `.env` à partir de `.env.example` et remplir les secrets.

2) Installer dépendances Python (virtualenv recommandé):

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

3) Appliquer les migrations:

```bash
python manage.py migrate
```

4) Construire le frontend (optionnel):

```bash
cd ../frontend
npm ci
npm run build
```

5) Configurer un service WSGI (gunicorn/uvicorn) et un reverse proxy (nginx).

Remarques:
- Assurez-vous que les variables `ORANGE_*`, `WAVE_*`, `MOOV_*` et `ORANGE_WEBHOOK_SECRET` sont configurées en production.
- Configurez aussi les variables SMTP pour les emails réels : `EMAIL_BACKEND`, `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `EMAIL_USE_SSL`, `DEFAULT_FROM_EMAIL`.
- Préférer Celery + Redis pour exécuter les payouts en production.
