from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
import json, hmac, hashlib
from unittest.mock import patch

from agroshop.apps.clients.models import Client, Vendeur
from agroshop.apps.produits.models import Categorie, Produit
from agroshop.apps.commandes.models import Commande, LigneCommande
from agroshop.apps.paiements.models import Paiement, Payout, AuditEntry
from agroshop.apps.paiements import service
from rest_framework.test import APIClient
from django.urls import reverse


class PaiementFlowTest(TestCase):

    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='client1', password='pass')
        self.vendor_user = User.objects.create_user(username='vendor1', password='pass')

        self.client = Client.objects.create(user=self.user, nom_complet='Client Test', telephone='+22370000001')
        self.vendeur = Vendeur.objects.create(user=self.vendor_user, nom_boutique='Boutique Test', telephone='+22376000001')

        self.cat = Categorie.objects.create(nom='Semences', type='semences')
        self.produit = Produit.objects.create(
            reference='P-001', nom='Mil Souna', slug='mil-souna', categorie=self.cat,
            vendeur=self.vendeur, description='Desc', description_courte='Courte', prix_unitaire=1000,
            quantite_stock=50
        )

        # Créer commande et ligne
        self.commande = Commande.objects.create(client=self.client)
        LigneCommande.objects.create(commande=self.commande, produit=self.produit, quantite=2, prix_unitaire=1000)
        self.commande.calculer_totaux()
        self.commande.confirmer()

    @override_settings(WEBHOOK_SECRET='testsecret')
    def test_webhook_confirme_cree_payout_and_audit(self):
        # Simuler création d'un paiement en attente
        paiement = Paiement.objects.create(
            commande=self.commande,
            operateur=Paiement.Operateur.ORANGE_MONEY,
            montant_client=self.commande.montant_total,
            commission_plateforme=0,
            montant_net_vendeur=self.commande.montant_total,
            telephone_payeur='+22370000002',
            reference_interne='REF1234',
        )

        # Construire payload webhook
        payload = {'order_id': paiement.reference_interne, 'status': 'success', 'txnid': 'TX123'}
        raw = json.dumps(payload).encode()
        sig = hmac.new(b'testsecret', raw, hashlib.sha256).hexdigest()

        # Appeler le handler
        ok = service.PaiementService.traiter_webhook_orange(raw, sig)
        self.assertTrue(ok)

        paiement.refresh_from_db()
        self.assertEqual(paiement.statut, Paiement.Statut.CONFIRME)

        # marquer_payee devrait avoir initié le payout
        self.commande.refresh_from_db()
        payouts = Payout.objects.filter(commande=self.commande)
        self.assertTrue(payouts.exists())
        payout = payouts.first()
        self.assertEqual(int(payout.montant_brut), int(self.commande.montant_total))

        # Audit entries exist
        audits = AuditEntry.objects.filter(object_type='Payout', object_id=str(payout.id))
        self.assertTrue(audits.exists())

    def test_initier_payout_uses_vendor_profile_mobile_when_configured(self):
        paiement = Paiement.objects.create(
            commande=self.commande,
            operateur=Paiement.Operateur.ORANGE_MONEY,
            montant_client=self.commande.montant_total,
            commission_plateforme=0,
            montant_net_vendeur=self.commande.montant_total,
            telephone_payeur='+22370000002',
            reference_interne='REFDEST1234',
            statut=Paiement.Statut.CONFIRME
        )

        self.vendeur.compte_mobile = '+22375143181'
        self.vendeur.save()

        payout = service.PaiementService.initier_payout(self.commande, frais_commission=0)
        self.assertEqual(payout.destination, '+22375143181')
        self.assertEqual(payout.vendeur, self.vendor_user)

    def test_initier_payout_uses_operator_default_when_vendor_mobile_missing(self):
        commande2 = Commande.objects.create(client=self.client)
        LigneCommande.objects.create(commande=commande2, produit=self.produit, quantite=2, prix_unitaire=1000)
        commande2.calculer_totaux()
        commande2.confirmer()

        paiement_wave = Paiement.objects.create(
            commande=commande2,
            operateur=Paiement.Operateur.WAVE,
            montant_client=commande2.montant_total,
            commission_plateforme=0,
            montant_net_vendeur=commande2.montant_total,
            telephone_payeur='+22370000003',
            reference_interne='REFDEST5678',
            statut=Paiement.Statut.CONFIRME
        )

        payout_wave = service.PaiementService.initier_payout(commande2, frais_commission=0)
        self.assertEqual(payout_wave.destination, '+22366390125')

    def test_execute_transfer_with_mocked_connector(self):
        # Créer un paiement et payout
        paiement = Paiement.objects.create(
            commande=self.commande,
            operateur=Paiement.Operateur.ORANGE_MONEY,
            montant_client=self.commande.montant_total,
            commission_plateforme=0,
            montant_net_vendeur=self.commande.montant_total,
            telephone_payeur='+22370000002',
            reference_interne='REF5678',
            statut=Paiement.Statut.CONFIRME
        )

        payout = service.PaiementService.initier_payout(self.commande, frais_commission=0, destination='+22376000001')
        # Forcer destination et statut
        payout.destination = '+22376000001'
        payout.statut = Payout.Statut.A_TRANSFERER
        payout.save()

        # Mock connector to avoid network
        from unittest.mock import patch
        with patch.object(service.PayoutTransferHandler, '_transfer_orange_money', return_value=(True, 'OK')):
            success, message = service.PayoutTransferHandler.execute_transfer(payout)
            self.assertTrue(success)
            payout.refresh_from_db()
            self.assertEqual(payout.statut, Payout.Statut.TRANSFERE)

            # Audit attempt recorded
            audit = AuditEntry.objects.filter(action='payout_transfer_attempt', object_id=str(payout.id))
            self.assertTrue(audit.exists())

    def test_execute_transfer_uses_default_destination_when_missing(self):
        self.vendeur.compte_mobile = '+22375143181'
        self.vendeur.save()

        paiement = Paiement.objects.create(
            commande=self.commande,
            operateur=Paiement.Operateur.ORANGE_MONEY,
            montant_client=self.commande.montant_total,
            commission_plateforme=0,
            montant_net_vendeur=self.commande.montant_total,
            telephone_payeur='+22370000002',
            reference_interne='REFDEST9999',
            statut=Paiement.Statut.CONFIRME
        )

        payout = service.PaiementService.initier_payout(self.commande, frais_commission=0)
        payout.destination = ''
        payout.save()

        with patch.object(service.PayoutTransferHandler, '_transfer_orange_money', return_value=(True, 'OK')):
            success, message = service.PayoutTransferHandler.execute_transfer(payout)
            self.assertTrue(success)
            payout.refresh_from_db()
            self.assertEqual(payout.destination, '+22375143181')
            self.assertEqual(payout.statut, Payout.Statut.TRANSFERE)

    def test_initier_paiement_idempotence(self):
        client_api = APIClient()
        client_api.force_authenticate(user=self.user)

        url = reverse('initier_paiement')
        payload = {
            'commande_id': str(self.commande.id),
            'operateur': 'orange_money',
            'telephone': '+22370000002'
        }
        idemp = 'test-key-123'

        # Première requête -> création (mock de l'initiation opérateur)
        from unittest.mock import patch

        def fake_initier(commande, telephone):
            # Simuler la création d'un paiement dans la base et retourner ses infos
            paiement = Paiement.objects.create(
                commande=commande,
                operateur=Paiement.Operateur.ORANGE_MONEY,
                montant_client=commande.montant_total,
                commission_plateforme=0,
                montant_net_vendeur=commande.montant_total,
                telephone_payeur=telephone,
                reference_interne='REFMOCK123',
                url_paiement='https://pay.test/abc',
            )
            return {'url_paiement': paiement.url_paiement, 'reference': paiement.reference_interne, 'paiement_id': str(paiement.id)}

        with patch.object(service.PaiementService, 'initier_orange_money', side_effect=fake_initier):
            resp1 = client_api.post(url, payload, format='json', HTTP_IDEMPOTENCY_KEY=idemp)
        self.assertEqual(resp1.status_code, 200)
        data1 = resp1.json()
        self.assertTrue(data1.get('paiement_id'))

        # Deuxième requête identique -> doit renvoyer la même payment id et note idempotent
        resp2 = client_api.post(url, payload, format='json', HTTP_IDEMPOTENCY_KEY=idemp)
        self.assertEqual(resp2.status_code, 200)
        data2 = resp2.json()
        self.assertEqual(data1.get('paiement_id'), data2.get('paiement_id'))
        self.assertEqual(data2.get('note'), 'idempotent_return')
