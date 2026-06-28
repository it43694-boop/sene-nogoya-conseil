Sécurité et migration des tokens
==============================

Recommandations immédiates pour réduire le risque XSS/vol de JWT :

- Ne stockez plus le `access_token` dans `localStorage` en production.
  - Utilisez un cookie `HttpOnly`, `Secure`, `SameSite=Lax` pour le `refresh token` côté backend.
  - Servez le `access token` en mémoire (session React) et renouvelez-le automatiquement via un endpoint protégé qui lit le `refresh token` cookie.

- Mettre en place une politique CSP stricte (ex: `default-src 'self'; script-src 'self' 'sha256-...'; object-src 'none'`).

- Auditez votre frontend pour éliminer tout point d'injection (danger : usage de `dangerouslySetInnerHTML`, évaluation dynamique de templates, insertion directe de HTML depuis l'API).

Exemple d'approche Django pour cookie HttpOnly (backend) :

1. Lors du login, renvoyer le `refresh` token dans un cookie sécurisé :

   - Cookie: `Set-Cookie: refresh=<token>; HttpOnly; Secure; Path=/; SameSite=Lax; Max-Age=2592000`

2. Créer un endpoint `POST /api/auth/refresh/` qui lit le cookie `refresh`, renvoie un nouvel `access` token (dans le body) et éventuellement renouvelle le cookie `refresh`.

3. Dans le frontend, stocker l'`access` en mémoire (state) et n'utiliser jamais `localStorage` pour ce token.

Pour migration progressive :
- Mettre en place CSP et Content-Type stricts, ajouter des en-têtes `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`.
- Remplacer la lecture/écriture de `localStorage` par un wrapper qui alerte/trace son usage, et déployer sur une période sans invalidation immédiate des sessions.

Voir aussi : OWASP Authentication Cheat Sheet et les recommandations Django sur les cookies sécurisés.
