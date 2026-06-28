from django.test import TestCase, Client
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.tokens import RefreshToken


class AuthCookieTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='tester', password='secret')
        self.client = Client()

    def test_refresh_with_cookie_returns_access_and_sets_new_cookie(self):
        refresh = RefreshToken.for_user(self.user)
        # Simuler le cookie HttpOnly envoyé par le navigateur
        self.client.cookies['refresh_token'] = str(refresh)

        resp = self.client.post('/api/auth/refresh/')
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn('access', data)
        # Le serveur doit renvoyer un nouveau cookie 'refresh_token'
        self.assertIn('refresh_token', resp.cookies)

    def test_refresh_without_cookie_is_401(self):
        resp = self.client.post('/api/auth/refresh/')
        self.assertEqual(resp.status_code, 401)