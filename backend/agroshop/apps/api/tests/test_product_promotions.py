from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from agroshop.apps.produits.models import Produit, Categorie


class ProductPromotionEndpointsTest(TestCase):
    def setUp(self):
        self.client_api = APIClient()
        self.categorie = Categorie.objects.create(nom='Semences', type='semences', description='Test', ordre=1)
        self.produit = Produit.objects.create(
            reference='SEM-TEST-001',
            nom='Maïs de démonstration',
            slug='mais-demo',
            categorie=self.categorie,
            description='Produit de test pour les offres du jour.',
            description_courte='Produit test',
            prix_unitaire=1200,
            quantite_stock=20,
            seuil_alerte=3,
            stock_reserve=0,
            actif=True,
            en_vedette=True,
            nouveau=True,
        )

    def test_offres_du_jour_endpoint_returns_products(self):
        response = self.client_api.get('/api/produits/offres_du_jour/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
        self.assertEqual(data[0]['id'], str(self.produit.id))
        self.assertIn('prix_promotion', data[0])
        self.assertIn('promotion_label', data[0])

    def test_packs_conseils_endpoint_returns_static_packs(self):
        response = self.client_api.get('/api/produits/packs_conseils/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        data = response.json()
        self.assertIsInstance(data, list)
        self.assertGreaterEqual(len(data), 1)
        self.assertIn('titre', data[0])
        self.assertIn('description', data[0])
        self.assertIn('lien', data[0])
