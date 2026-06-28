const { test, expect } = require('@playwright/test');

// Prérequis: backend Django en marche (`http://localhost:8000`) et frontend dev server (`http://localhost:3000`) ou build servi

test.describe('Auth flow (cookie refresh)', () => {
  test('login then refresh via cookie keeps session', async ({ page }) => {
    // Aller sur la page d'accueil et ouvrir la connexion
    await page.goto('/');
    await page.waitForSelector('text=Se connecter', { timeout: 15000 });
    await page.click('text=Se connecter');

    // Remplacer par un compte de test existant sur votre dev local
    const telephone = process.env.TEST_USER_PHONE || 'tester';
    const password = process.env.TEST_USER_PASSWORD || 'secret';

    await page.waitForSelector('input[type="text"]', { timeout: 15000 });
    await page.fill('input[type="text"]', telephone);
    await page.fill('input[type="password"]', password);
    await Promise.all([
      page.click('button[type="submit"]'),
      page.waitForNavigation({ waitUntil: 'networkidle' }),
    ]);

    // On doit être redirigé (ex: /client)
    expect(page.url()).not.toContain('/login');

    // Reload pour forcer l'init() qui appelle /auth/refresh/
    await page.reload({ waitUntil: 'networkidle' });

    // Vérifier qu'on reste connecté (présence d'un bouton Déconnexion)
    await page.waitForSelector('button:has-text("Déconnexion")', { timeout: 15000 });
  });
});
