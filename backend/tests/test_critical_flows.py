from django.test import TestCase, override_settings
from rest_framework.test import APIClient
from django.contrib.auth.models import User
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from agroshop.apps.produits.models import Produit, Categorie
from agroshop.apps.clients.models import Client


class CriticalFlowsTests(TestCase):
    def setUp(self):
        self.client_api = APIClient()

    def test_initier_paiement_requires_auth(self):
        resp = self.client_api.post('/api/paiements/initier/', {}, format='json')
        self.assertIn(resp.status_code, (401, 403))

    def test_webhook_orange_signature_rejected(self):
        # Appel webhook sans en-tête signature doit renvoyer 403
        resp = self.client_api.post('/api/paiements/orange/webhook/', data='{}', content_type='application/json')
        self.assertEqual(resp.status_code, 403)

    def test_create_commande_atomic(self):
        # Création d'un utilisateur client et d'un produit, puis création de commande atomique
        user = User.objects.create_user(username='testuser', password='pass')
        client_profile = Client.objects.create(user=user, nom_complet='Test', telephone='+22376000001')

        from agroshop.apps.produits.models import Categorie
        categorie = Categorie.objects.create(nom='Cat1', type='standard')

        produit = Produit.objects.create(
            reference='P-001', nom='Prod1', prix_unitaire=1000,
            quantite_stock=5, actif=True, unite='kg', categorie=categorie
        )

        # Forcer authentification
        self.client_api.force_authenticate(user=user)

        payload = {
            'lignes': [{'produit_id': str(produit.id), 'quantite': 2}],
            'mode_retrait': 'livraison'
        }

        resp = self.client_api.post('/api/commandes/', data=payload, format='json')
        # Soit créé (201) soit erreur métier (400) mais ne doit pas produire 500
        self.assertIn(resp.status_code, (201, 400))

    def test_panier_persistant_et_checkout(self):
        user = User.objects.create_user(username='client2', password='pass')
        client_profile = Client.objects.create(user=user, nom_complet='Client 2', telephone='+22376000002')
        categorie = Categorie.objects.create(nom='Cat2', type='standard')
        produit = Produit.objects.create(
            reference='P-002', nom='Prod2', prix_unitaire=1500,
            quantite_stock=5, actif=True, unite='kg', categorie=categorie
        )

        self.client_api.force_authenticate(user=user)
        payload = {
            'lignes': [{'produit_id': str(produit.id), 'quantite': 2}],
            'mode_retrait': 'livraison',
        }

        save_resp = self.client_api.post('/api/commandes/sauvegarder_panier/', data=payload, format='json')
        self.assertEqual(save_resp.status_code, 200)
        panier_id = save_resp.data.get('id')
        self.assertIsNotNone(panier_id)

        get_resp = self.client_api.get('/api/commandes/panier/')
        self.assertEqual(get_resp.status_code, 200)
        self.assertEqual(get_resp.data.get('id'), panier_id)
        self.assertEqual(len(get_resp.data.get('lignes', [])), 1)

        checkout_resp = self.client_api.post(f'/api/commandes/{panier_id}/checkout/', data=payload, format='json')
        self.assertEqual(checkout_resp.status_code, 200)
        self.assertEqual(checkout_resp.data.get('statut'), 'confirmee')

        produit.refresh_from_db()
        self.assertEqual(produit.stock_reserve, 2)

    def test_import_csv_robuste_locale(self):
        user = User.objects.create_user(username='admin1', password='pass')
        User.objects.filter(pk=user.pk).update(is_staff=True)
        categorie = Categorie.objects.create(nom='Cat3', type='standard')
        produit = Produit.objects.create(
            reference='P-003', nom='Prod3', prix_unitaire=2000,
            quantite_stock=10, seuil_alerte=3, actif=True, unite='kg', categorie=categorie
        )

        user.is_staff = True
        user.save()
        self.client_api.force_authenticate(user=user)
        csv_content = b'reference,prix_unitaire,quantite_stock,seuil_alerte\nP-003,2 500,15,5\n'
        fichier = SimpleUploadedFile('produits.csv', csv_content, content_type='text/csv')
        resp = self.client_api.post(
            '/api/produits/import_csv/',
            {'file': fichier},
            format='multipart'
        )
        self.assertEqual(resp.status_code, 200)
        produit.refresh_from_db()
        self.assertEqual(int(produit.prix_unitaire), 2500)
        self.assertEqual(produit.quantite_stock, 15)
        self.assertEqual(produit.seuil_alerte, 5)
