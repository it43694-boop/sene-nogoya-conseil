Guide rapide pour déployer Frontend + Functions sur Firebase

1) Installer Firebase CLI

```bash
npm install -g firebase-tools
firebase login
```

2) Initialiser projet (sélectionner Hosting, Functions, Firestore)

```bash
firebase init
# choisir project, hosting (public = frontend/build), functions (node 18)
```

3) Configurer functions secrets (exemples)

```bash
firebase functions:config:set payments.webhook_secret="your-webhook-secret"
firebase functions:config:set payments.backend_url="https://api.agroshop.ml/api/mobilemoney/webhook/"
```

4) Déployer

```bash
# build frontend
cd frontend
npm ci
npm run build
# deploy hosting + functions
firebase deploy --only hosting,functions
```

5) Vérifier
- Hosting: https://PROJECT_ID.web.app ou ton domaine personnalisé
- Functions: console Firebase → functions → logs

Remarque: NE PAS mettre les clés de paiement dans le code client. Utiliser `functions:config` ou Secret Manager.