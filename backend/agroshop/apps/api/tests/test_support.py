from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from django.core import mail
from django.contrib.auth import get_user_model


class SupportRequestTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.user = get_user_model().objects.create_user(
            username='supportuser',
            password='secret',
            email='support@example.com'
        )

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_support_contact_sends_email(self):
        payload = {
            'support_type': 'conseil',
            'sujet': 'Demande de conseil agronome AgroShop',
            'message': 'Je souhaite un conseil technique sur mes cultures.',
            'contexte': 'Page produit /produit/123',
            'email': 'client@example.com',
            'telephone': '+22377700000',
        }

        response = self.client_api.post('/api/support/contact/', data=payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        message = mail.outbox[0]
        self.assertEqual(message.subject, payload['sujet'])
        self.assertIn(payload['message'], message.body)
        self.assertIn('Type de demande : conseil', message.body)
        self.assertEqual(message.reply_to, [payload['email']])

    @override_settings(EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
    def test_support_contact_falls_back_to_authenticated_email(self):
        self.client_api.force_authenticate(user=self.user)

        payload = {
            'support_type': 'commande',
            'sujet': 'Question sur ma commande',
            'message': 'Je n’ai pas reçu ma confirmation de commande.',
            'contexte': 'Page commande',
        }

        response = self.client_api.post('/api/support/contact/', data=payload, format='json')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(mail.outbox), 1)

        message = mail.outbox[0]
        self.assertEqual(message.reply_to, [self.user.email])
        self.assertIn('Email : support@example.com', message.body)

    def test_support_contact_requires_message(self):
        payload = {
            'support_type': 'autre',
            'sujet': 'Requête sans message',
            'email': 'client@example.com',
        }

        response = self.client_api.post('/api/support/contact/', data=payload, format='json')
        self.assertEqual(response.status_code, 400)
        data = response.json()
        self.assertIn('erreur', data)
        self.assertEqual(data['erreur'], 'Les données envoyées sont invalides.')
        self.assertEqual(data.get('code'), 'ValidationError')
