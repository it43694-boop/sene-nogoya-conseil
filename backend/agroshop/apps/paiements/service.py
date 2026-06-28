"""
AGROSHOP MALI — Paiements Mobile Money
Orange Money Mali · Wave Mali · Moov Money (Flooz)
Architecture : initiation → attente webhook → confirmation
"""
import requests
import hashlib
import hmac
import json
import uuid as uuid_lib
from datetime import timedelta
from django.utils import timezone
from django.conf import settings
import logging

from .models import Paiement
from .models import AuditEntry

logger = logging.getLogger(__name__)


class PaiementService:
    """
    Service centralisé pour tous les opérateurs de paiement au Mali.
    Pattern : chaque opérateur a sa méthode initier_xxx() et son webhook.
    """

    # ----------------------------------------------------------
    # ORANGE MONEY MALI
    # ----------------------------------------------------------

    @staticmethod
    def initier_orange_money(commande, telephone):
        """
        Initie un paiement Orange Money Mali.
        Retourne l'URL de paiement vers laquelle rediriger le client.
        """
        # Normaliser le numéro de téléphone
        tel = telephone.replace('+', '').replace(' ', '')
        if tel.startswith('223'):
            tel = tel[3:]  # Enlever l'indicatif pour Orange Mali

        reference = str(uuid_lib.uuid4()).replace('-', '')[:20]

        # Créer l'enregistrement de paiement
        paiement = Paiement.objects.create(
            commande=commande,
            operateur=Paiement.Operateur.ORANGE_MONEY,
            montant_client=commande.montant_total,
            commission_plateforme=0,  # À calculer lors de la confirmation
            montant_net_vendeur=commande.montant_total,
            telephone_payeur=telephone,
            reference_interne=reference,
            date_expiration=timezone.now() + timedelta(minutes=30)
        )

        # Obtenir le token d'accès Orange
        token = PaiementService._get_orange_token()
        if not token:
            raise Exception("Impossible d'obtenir le token Orange Money")

        headers = {
            'Authorization': f'Bearer {token}',
            'Content-Type': 'application/json',
            'X-AUTH-TOKEN': settings.ORANGE_SUBSCRIPTION_KEY if hasattr(settings, 'ORANGE_SUBSCRIPTION_KEY') else ''
        }

        payload = {
            'merchant_key': settings.ORANGE_MERCHANT_KEY,
            'currency': 'XOF',
            'order_id': reference,
            'amount': str(int(commande.montant_total)),
            'return_url': f"{settings.SITE_URL}/commande/{commande.numero}/confirmation/",
            'cancel_url': f"{settings.SITE_URL}/panier/",
            'notif_url': f"{settings.API_URL}/api/paiements/orange/webhook/",
            'lang': 'fr',
            'reference': f"AgriShop {commande.numero}"
        }

        try:
            base_url = settings.ORANGE_BASE_URL
            response = requests.post(
                f"{base_url}/webpayment",
                json=payload,
                headers=headers,
                timeout=15
            )
            response.raise_for_status()
            data = response.json()

            pay_url = data.get('payment_url', '')
            paiement.url_paiement = pay_url
            paiement.statut = Paiement.Statut.EN_ATTENTE
            paiement.save()

            logger.info(f"Orange Money initié: {commande.numero} | ref: {reference}")
            return {'url_paiement': pay_url, 'reference': reference, 'paiement_id': str(paiement.id)}

        except requests.RequestException as e:
            paiement.statut = Paiement.Statut.ECHOUE
            paiement.save()
            logger.error(f"Erreur Orange Money: {e}")
            raise Exception(f"Erreur de connexion Orange Money: {str(e)}")

    @staticmethod
    def _get_orange_token():
        """Obtient le token OAuth2 Orange Money (valide 90 jours)"""
        import base64
        client_id = settings.ORANGE_CLIENT_ID
        client_secret = settings.ORANGE_CLIENT_SECRET

        if not client_id or not client_secret:
            logger.error("Impossible d'obtenir le token Orange : ORANGE_CLIENT_ID/ORANGE_CLIENT_SECRET manquants")
            return None

        credentials = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
        token_url = getattr(settings, 'ORANGE_TOKEN_URL', 'https://api.orange.com/oauth/v3/token')

        try:
            response = requests.post(
                token_url,
                headers={
                    'Authorization': f'Basic {credentials}',
                    'Content-Type': 'application/x-www-form-urlencoded'
                },
                data={'grant_type': 'client_credentials'},
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            token = data.get('access_token')
            if not token:
                logger.error(f"Token Orange absent dans la réponse : {data}")
            return token
        except requests.RequestException as e:
            response = getattr(e, 'response', None)
            try:
                erreur = response.json() if response is not None else str(e)
            except Exception:
                erreur = str(e)
            logger.error(
                f"Erreur token Orange : status={getattr(response, 'status_code', 'n/a')} body={erreur}"
            )
            return None

    @staticmethod
    def traiter_webhook_orange(donnees_brutes, signature_header):
        """
        Traite la notification de paiement envoyée par Orange Money.
        CRITIQUE : Toujours vérifier la signature avant de traiter.
        """
        # 1. Vérification de la signature (sécurité anti-fraude)
        secret = getattr(settings, 'ORANGE_WEBHOOK_SECRET', None) or getattr(settings, 'WEBHOOK_SECRET', None)
        if not secret:
            logger.warning("Aucun secret webhook Orange configuré")
            raise PermissionError("Secret webhook non configuré")

        signature_attendue = hmac.new(
            secret.encode(),
            donnees_brutes,
            hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature_attendue, signature_header or ''):
            logger.warning("Webhook Orange Money: signature invalide")
            raise PermissionError("Signature webhook invalide")

        # 2. Parser les données
        try:
            data = json.loads(donnees_brutes)
        except json.JSONDecodeError:
            raise ValueError("Données webhook malformées")

        reference = data.get('order_id') or data.get('reference')
        statut_operateur = data.get('status', '').lower()
        transaction_id = data.get('txnid') or data.get('transaction_id', '')

        # 3. Retrouver le paiement
        try:
            paiement = Paiement.objects.get(reference_interne=reference)
        except Paiement.DoesNotExist:
            logger.error(f"Webhook Orange: paiement introuvable pour ref {reference}")
            return False

        # Idempotence: si ce webhook a déjà été traité, ignorer
        if paiement.statut == Paiement.Statut.CONFIRME:
            # Si la transaction est la même, c'est un duplicate benign
            if paiement.transaction_id_operateur and paiement.transaction_id_operateur == transaction_id:
                logger.info(f"Webhook Orange duplicate ignoré pour {reference} txn={transaction_id}")
                return True
            # Si paiement déjà confirmé mais txn diffère, logguer et ignorer pour éviter double processing
            logger.warning(f"Webhook Orange reçu mais paiement déjà confirmé pour {reference} (existing txn={paiement.transaction_id_operateur}, incoming={transaction_id})")
            return True

        # Stocker les données brutes pour l'audit
        paiement.donnees_webhook = data
        paiement.transaction_id_operateur = transaction_id

        # 4. Traiter selon le statut
        if statut_operateur in ('success', 'successful', 'completed'):
            paiement.statut = Paiement.Statut.CONFIRME
            if not paiement.date_confirmation:
                paiement.date_confirmation = timezone.now()
            paiement.save()

            # Audit: paiement confirmé
            try:
                AuditEntry.objects.create(
                    action='paiement_confirme',
                    object_type='Paiement',
                    object_id=str(paiement.id),
                    data={'reference': reference, 'transaction_id': transaction_id, 'operateur_status': statut_operateur}
                )
            except Exception:
                logger.exception('Impossible de créer l\'audit pour paiement confirmé')

            # Ne marquer la commande payée que si elle n'est pas déjà passée en PAYEE
            try:
                if paiement.commande.statut != paiement.commande.Statut.PAYEE:
                    paiement.commande.marquer_payee(transaction_id)
                    logger.info(f"Paiement confirmé: {paiement.commande.numero} | txn: {transaction_id}")
                else:
                    logger.info(f"Commande déjà payée: {paiement.commande.numero} | txn: {transaction_id}")
            except Exception as e:
                logger.exception(f"Erreur marquer_payee: {e}")
                return False

        elif statut_operateur in ('failed', 'cancelled', 'timeout'):
            paiement.statut = Paiement.Statut.ECHOUE
            paiement.save()
            # Libérer le stock réservé
            PaiementService._liberer_stock_reserve(paiement.commande)
            logger.info(f"Paiement échoué: {paiement.commande.numero}")

        return True

    # ----------------------------------------------------------
    # WAVE MALI
    # ----------------------------------------------------------

    @staticmethod
    def initier_wave(commande, telephone):
        """
        Initie un paiement Wave Mali.
        Wave utilise une API simple avec redirection vers leur app.
        """
        reference = str(uuid_lib.uuid4())

        paiement = Paiement.objects.create(
            commande=commande,
            operateur=Paiement.Operateur.WAVE,
            montant_client=commande.montant_total,
            commission_plateforme=0,  # À calculer lors de la confirmation
            montant_net_vendeur=commande.montant_total,
            telephone_payeur=telephone,
            reference_interne=reference,
            date_expiration=timezone.now() + timedelta(minutes=20)
        )

        headers = {
            'Authorization': f"Bearer {settings.WAVE_API_KEY}",
            'Content-Type': 'application/json'
        }

        payload = {
            'amount': str(int(commande.montant_total)),
            'currency': 'XOF',
            'client_reference': reference,
            'success_url': f"{settings.SITE_URL}/commande/{commande.numero}/confirmation/",
            'error_url': f"{settings.SITE_URL}/panier/",
        }

        try:
            base_url = settings.WAVE_BASE_URL
            response = requests.post(
                f"{base_url}/checkout/sessions",
                json=payload,
                headers=headers,
                timeout=15
            )
            response.raise_for_status()
            data = response.json()

            pay_url = data.get('wave_launch_url', '')
            paiement.url_paiement = pay_url
            paiement.statut = Paiement.Statut.EN_ATTENTE
            paiement.save()

            logger.info(f"Wave initié: {commande.numero}")
            return {'url_paiement': pay_url, 'reference': reference, 'paiement_id': str(paiement.id)}

        except requests.RequestException as e:
            paiement.statut = Paiement.Statut.ECHOUE
            paiement.save()
            logger.error(f"Erreur Wave: {e}")
            raise Exception(f"Erreur Wave: {str(e)}")

    @staticmethod
    def traiter_webhook_wave(donnees_brutes, signature_header):
        """Traite la notification Wave — même logique que Orange"""
        # Wave: preferer WAVE_WEBHOOK_SECRET, fallback vers WAVE_SECRET_KEY
        secret = getattr(settings, 'WAVE_WEBHOOK_SECRET', None) or getattr(settings, 'WAVE_SECRET_KEY', None)
        if not secret:
            logger.warning("Aucun secret webhook Wave configuré")
            raise PermissionError("Secret webhook Wave non configuré")

        signature_attendue = hmac.new(
            secret.encode(), donnees_brutes, hashlib.sha256
        ).hexdigest()

        if not hmac.compare_digest(signature_attendue, signature_header or ''):
            raise PermissionError("Signature Wave invalide")

        data = json.loads(donnees_brutes)
        reference = data.get('client_reference')
        statut = data.get('payment_status', '').lower()

        try:
            paiement = Paiement.objects.get(reference_interne=reference)
        except Paiement.DoesNotExist:
            return False

        # Idempotence: si déjà confirmé, ignorer
        incoming_txn = data.get('id', '')
        if paiement.statut == Paiement.Statut.CONFIRME:
            if paiement.transaction_id_operateur and paiement.transaction_id_operateur == incoming_txn:
                logger.info(f"Webhook Wave duplicate ignoré pour {reference} txn={incoming_txn}")
                return True
            logger.warning(f"Webhook Wave reçu mais paiement déjà confirmé pour {reference} (existing txn={paiement.transaction_id_operateur}, incoming={incoming_txn})")
            return True

        paiement.donnees_webhook = data
        paiement.transaction_id_operateur = incoming_txn

        if statut == 'succeeded':
            paiement.statut = Paiement.Statut.CONFIRME
            if not paiement.date_confirmation:
                paiement.date_confirmation = timezone.now()
            paiement.save()
            try:
                if paiement.commande.statut != paiement.commande.Statut.PAYEE:
                    paiement.commande.marquer_payee(incoming_txn)
                else:
                    logger.info(f"Commande déjà payée: {paiement.commande.numero} | txn: {incoming_txn}")
            except Exception:
                logger.exception('Erreur lors de marquer_payee depuis webhook Wave')

        elif statut in ('failed', 'cancelled'):
            paiement.statut = Paiement.Statut.ECHOUE
            paiement.save()
            PaiementService._liberer_stock_reserve(paiement.commande)

        return True

    # ----------------------------------------------------------
    # MOOV MONEY (FLOOZ) MALI
    # ----------------------------------------------------------

    @staticmethod
    def initier_moov_money(commande, telephone):
        """
        Initie un paiement Moov Money (Flooz) Mali.
        Moov utilise souvent une API USSD push — le client reçoit une demande sur son téléphone.
        """
        reference = f"AGRI-{commande.numero}-{uuid_lib.uuid4().hex[:8].upper()}"

        paiement = Paiement.objects.create(
            commande=commande,
            operateur=Paiement.Operateur.MOOV_MONEY,
            montant_client=commande.montant_total,
            commission_plateforme=0,  # À calculer lors de la confirmation
            montant_net_vendeur=commande.montant_total,
            telephone_payeur=telephone,
            reference_interne=reference,
            date_expiration=timezone.now() + timedelta(minutes=30)
        )

        tel = telephone.replace('+223', '').replace(' ', '')

        payload = {
            'username': settings.MOOV_USERNAME,
            'password': settings.MOOV_PASSWORD,
            'msisdn': f"223{tel}",
            'amount': str(int(commande.montant_total)),
            'external_id': reference,
            'description': f"AgriShop Mali - {commande.numero}",
            'callback_url': f"{settings.API_URL}/api/paiements/moov/webhook/"
        }

        try:
            base_url = settings.MOOV_BASE_URL
            response = requests.post(
                f"{base_url}/payment/request",
                json=payload,
                timeout=15
            )
            response.raise_for_status()
            data = response.json()

            paiement.statut = Paiement.Statut.EN_ATTENTE
            paiement.save()

            logger.info(f"Moov Money initié: {commande.numero} | tel: {telephone}")
            return {
                'message': 'Demande envoyée sur votre téléphone Moov. Entrez votre code PIN Flooz pour confirmer.',
                'reference': reference,
                'paiement_id': str(paiement.id)
            }

        except requests.RequestException as e:
            paiement.statut = Paiement.Statut.ECHOUE
            paiement.save()
            logger.error(f"Erreur Moov Money: {e}")
            raise Exception(f"Erreur Moov Money: {str(e)}")

    # ----------------------------------------------------------
    # UTILITAIRES COMMUNS
    # ----------------------------------------------------------

    @staticmethod
    def _liberer_stock_reserve(commande):
        """Libère le stock réservé si le paiement échoue"""
        from agroshop.apps.commandes.models import Commande
        if commande.statut == Commande.Statut.CONFIRMEE:
            for ligne in commande.lignes.all():
                produit = ligne.produit
                produit.stock_reserve = max(0, produit.stock_reserve - ligne.quantite)
                produit.save()
            commande.statut = Commande.Statut.ANNULEE
            commande.save()
            logger.info(f"Stock libéré pour commande annulée: {commande.numero}")

    @staticmethod
    @staticmethod
    def _normaliser_destination(destination):
        if isinstance(destination, list):
            destination = [str(d).strip() for d in destination if str(d).strip()]
            return ', '.join(destination)
        if isinstance(destination, str):
            return destination.strip()
        return ''

    @staticmethod
    def _default_payout_destination(operateur):
        """Retourne un numéro de destination par défaut selon l'opérateur de paiement."""
        if operateur == Paiement.Operateur.ORANGE_MONEY:
            return '+22375143181'
        if operateur == Paiement.Operateur.WAVE:
            return '+22366390125'
        return ''

    @staticmethod
    def _get_unique_vendeur_profile(commande):
        """Tente de retrouver le vendeur unique lié à la commande."""
        vendeurs = {
            ligne.produit.vendeur for ligne in commande.lignes.all()
            if ligne.produit and ligne.produit.vendeur
        }
        if len(vendeurs) == 1:
            return next(iter(vendeurs))
        return None

    @staticmethod
    def _derive_payout_vendeur(commande):
        vendor_profile = PaiementService._get_unique_vendeur_profile(commande)
        return vendor_profile.user if vendor_profile and vendor_profile.user else None

    @staticmethod
    def _destination_from_vendeur_profile(vendeur_profile):
        """Retourne la destination configurée du vendeur si elle existe."""
        if not vendeur_profile:
            return ''
        if vendeur_profile.compte_mobile:
            return vendeur_profile.compte_mobile.strip()
        if vendeur_profile.iban:
            return vendeur_profile.iban.strip()
        return ''

    @staticmethod
    def initier_payout(commande, frais_commission=0, destination=''):
        """Crée un enregistrement de payout ESCROW vers le vendeur après paiement confirmé.
        
        Liens comptables:
        - Payout.montant_brut = commande.montant_total
        - Payout.commission = frais_commission
        - Payout.montant_net = montant_brut - commission
        - Payout -> Paiement pour traçabilité
        """
        from django.utils import timezone
        from agroshop.apps.paiements.models import Payout, Paiement

        montant_brut = int(commande.montant_total)
        commission = int(frais_commission)
        montant_net = max(0, montant_brut - commission)
        
        # Récupérer le paiement associé
        paiement = commande.paiements.filter(statut=Paiement.Statut.CONFIRME).first()
        
        # Lien au vendeur (via Produit ou commande)
        vendor_profile = PaiementService._get_unique_vendeur_profile(commande)
        vendeur = PaiementService._derive_payout_vendeur(commande)
        destination = PaiementService._normaliser_destination(destination)
        if not destination:
            destination = PaiementService._destination_from_vendeur_profile(vendor_profile)
        if not destination and paiement is not None:
            destination = PaiementService._default_payout_destination(paiement.operateur)

        # Créer/mettre à jour le payout
        payout, created = Payout.objects.get_or_create(
            commande=commande,
            defaults={
                'paiement': paiement,
                'vendeur': vendeur,
                'statut': Payout.Statut.A_TRANSFERER,
                'montant_brut': montant_brut,
                'commission_plateforme': commission,
                'montant_net': montant_net,
                'devise': 'XOF',
                'destination': destination,
            }
        )

        if not created:
            payout.paiement = paiement
            payout.vendeur = vendeur
            payout.statut = Payout.Statut.A_TRANSFERER
            payout.montant_brut = montant_brut
            payout.commission_plateforme = commission
            payout.montant_net = montant_net
            if destination:
                payout.destination = destination
            payout.save()

        logger.info(
            f"Payout ESCROW initié: commande={commande.numero} | brut={montant_brut} | commission={commission} | net={montant_net} FCFA | dest={destination}"
        )
        # Audit: payout initié
        try:
            AuditEntry.objects.create(
                action='payout_initiated',
                object_type='Payout',
                object_id=str(payout.id),
                data={'commande': commande.numero, 'montant_brut': montant_brut, 'montant_net': montant_net}
            )
        except Exception:
            logger.exception('Impossible de créer l\'audit pour payout initié')
        return payout

    @staticmethod
    def executer_payout(payout, reference_externe='', destination=''):
        """Marque un payout comme TRANSFÉRÉ vers le vendeur (ESCROW confirmé).
        
        Après exécution du payout :
        - Statut passe à TRANSFERE (après transfert réel réussi)
        - Commande peut avancer en PREPARATION
        
        NOTE: Cette méthode lance le transfert RÉEL via PayoutTransferHandler.
        Le transfert est asynchrone avec réessais exponentiels en cas d'échec.
        """
        from django.utils import timezone

        if payout.statut not in [Payout.Statut.A_TRANSFERER, Payout.Statut.INITIE]:
            raise ValueError(f"Le payout ne peut être transféré que s'il est dans l'état A_TRANSFERER ou INITIÉ. État actuel: {payout.statut}")

        destination = PaiementService._normaliser_destination(destination)
        if destination:
            payout.destination = destination
        
        if reference_externe:
            payout.reference_externe = reference_externe
        
        payout.statut = Payout.Statut.A_TRANSFERER
        payout.save()
        
        # Lancer le transfert réel de manière asynchrone (ou synchrone selon config)
        # En production, cela devrait être lancé via une task Celery
        try:
            success, message = PayoutTransferHandler.execute_transfer(payout)
            if success:
                logger.info(f"Payout {payout.commande.numero} transféré avec succès")
                return payout
            else:
                logger.warning(f"Payout {payout.commande.numero} - Transfert programmé ou en attente: {message}")
                return payout
        except Exception as e:
            logger.error(f"Exception lors du transfert payout {payout.commande.numero}: {e}")
            # Le handler a déjà enregistré l'erreur et programmé le réessai
            return payout

    @staticmethod
    def signaler_echec_payout(payout, message=''):
        payout.statut = Payout.Statut.ECHOUE
        payout.message = message
        payout.save()
        logger.warning(f"Payout échoué pour commande {payout.commande.numero}: {message}")

    @staticmethod
    def verifier_statut_paiement(paiement_id):
        """
        Vérifie le statut d'un paiement directement auprès de l'opérateur.
        Utile si le webhook n'est pas arrivé (réseau instable au Mali).
        """
        try:
            paiement = Paiement.objects.get(id=paiement_id)
        except Paiement.DoesNotExist:
            return None

        if paiement.statut == Paiement.Statut.CONFIRME:
            return paiement.statut

        # Vérification active selon l'opérateur
        if paiement.operateur == Paiement.Operateur.ORANGE_MONEY:
            return PaiementService._verifier_statut_orange(paiement)
        elif paiement.operateur == Paiement.Operateur.WAVE:
            return PaiementService._verifier_statut_wave(paiement)

        return paiement.statut

    @staticmethod
    def _verifier_statut_orange(paiement):
        """Interroge l'API Orange pour vérifier le statut d'une transaction"""
        token = PaiementService._get_orange_token()
        if not token:
            return paiement.statut

        try:
            base_url = settings.ORANGE_BASE_URL
            response = requests.get(
                f"{base_url}/paymentstatus/{paiement.reference_interne}",
                headers={'Authorization': f'Bearer {token}'},
                timeout=10
            )
            data = response.json()
            statut = data.get('status', '').lower()
            if statut in ('success', 'completed'):
                if paiement.statut != Paiement.Statut.CONFIRME:
                    paiement.statut = Paiement.Statut.CONFIRME
                    paiement.date_confirmation = timezone.now()
                    paiement.save()
                    paiement.commande.marquer_payee(data.get('txnid', ''))
        except Exception as e:
            logger.error(f"Erreur vérif statut Orange: {e}")

        return paiement.statut

    @staticmethod
    def _verifier_statut_wave(paiement):
        try:
            base_url = settings.WAVE_BASE_URL
            response = requests.get(
                f"{base_url}/checkout/sessions/{paiement.reference_interne}",
                headers={'Authorization': f"Bearer {settings.WAVE_API_KEY}"},
                timeout=10
            )
            data = response.json()
            if data.get('payment_status') == 'succeeded':
                paiement.statut = Paiement.Statut.CONFIRME
                paiement.date_confirmation = timezone.now()
                paiement.save()
                paiement.commande.marquer_payee(data.get('id', ''))
        except Exception as e:
            logger.error(f"Erreur vérif statut Wave: {e}")
        return paiement.statut


# ============================================================
# PAYOUT TRANSFER HANDLER (Transfert réel au vendeur)
# ============================================================

class PayoutTransferHandler:
    """
    Gère les transferts réels de payout au vendeur.
    - Détecte la méthode de transfert optimal
    - Effectue tentatives + réessais exponentiels
    - Gère rollback et notifications
    - Logs détaillés pour audit
    """

    # Délais de réessai exponentiels (en secondes)
    RETRY_DELAYS = [
        300,      # 5 min après 1ère tentative échouée
        900,      # 15 min après 2ème tentative
        3600,     # 1h après 3ème tentative
        14400,    # 4h après 4ème tentative
        86400,    # 24h après 5ème tentative (puis abandon)
    ]

    @staticmethod
    def execute_transfer(payout):
        """
        Exécute le transfert d'un payout vers le vendeur.
        Gère les tentatives, réessais, et notifications.
        
        Retourne: (success: bool, message: str)
        """
        from agroshop.apps.paiements.models import Payout
        
        if payout.statut != Payout.Statut.A_TRANSFERER:
            return False, f"Payout n'est pas dans l'état A_TRANSFERER (état actuel: {payout.statut})"
        
        if not payout.peut_etre_retente():
            if payout.tentatives >= 5:
                payout.statut = Payout.Statut.ECHOUE
                payout.save()
                PayoutTransferHandler._notifier_echec_vendeur(payout, "Nombre maximum de tentatives dépassé")
                logger.error(f"Payout {payout.id} abandonnée après 5 tentatives")
                return False, "Nombre maximum de tentatives dépassé"
            else:
                return False, "En attente de réessai programmé"
        
        # Incrémenter le compteur de tentatives
        payout.tentatives += 1
        payout.derniere_tentative = timezone.now()
        
        # Déterminer la méthode de transfert
        methode = PayoutTransferHandler._detect_transfer_method(payout)
        payout.methode_transfert = methode

        # Si aucune destination n'est fournie, appliquer une destination par défaut en fonction de l'opérateur
        if not payout.destination and payout.paiement is not None:
            vendor_profile = None
            if payout.vendeur and hasattr(payout.vendeur, 'vendor_profile'):
                vendor_profile = payout.vendeur.vendor_profile
            if not payout.destination:
                payout.destination = PaiementService._destination_from_vendeur_profile(vendor_profile)
            if not payout.destination:
                default_destination = PaiementService._default_payout_destination(payout.paiement.operateur)
                if default_destination:
                    payout.destination = default_destination
            if payout.destination:
                payout.save()
        
        try:
            # Exécuter le transfert selon la méthode
            if methode == 'orange_money':
                success, message = PayoutTransferHandler._transfer_orange_money(payout)
            elif methode == 'wave':
                success, message = PayoutTransferHandler._transfer_wave(payout)
            elif methode == 'moov_money':
                success, message = PayoutTransferHandler._transfer_moov_money(payout)
            elif methode == 'iban':
                success, message = PayoutTransferHandler._transfer_iban(payout)
            else:
                success, message = False, "Méthode de transfert non supportée"
            
            # Enregistrer la tentative
            payout.ajouter_log(payout.tentatives, 'success' if success else 'echec', message)

            # Audit: tentative de transfert
            try:
                AuditEntry.objects.create(
                    action='payout_transfer_attempt',
                    object_type='Payout',
                    object_id=str(payout.id),
                    data={'tentative': payout.tentatives, 'success': bool(success), 'message': message}
                )
            except Exception:
                logger.exception('Impossible de créer l\'audit pour tentative de payout')
            
            if success:
                # Transfert réussi
                payout.statut = Payout.Statut.TRANSFERE
                payout.date_confirmation = timezone.now()
                payout.date_paiement = timezone.now()
                payout.save()
                
                # Notifier le vendeur
                PayoutTransferHandler._notifier_succes_vendeur(payout)
                
                # Avancer la commande en PREPARATION
                try:
                    commande = payout.commande
                    peut_avancer, raison = commande.peut_avancer_preparation()
                    if peut_avancer:
                        commande.avancer_preparation()
                        logger.info(f"Commande {commande.numero} avancée en PREPARATION (payout réussi)")
                except Exception as e:
                    logger.warning(f"Impossible d'avancer commande après transfert: {e}")
                
                logger.info(f"Payout {payout.commande.numero} transféré avec succès via {methode}")
                return True, message
            else:
                # Transfert échoué - programmer réessai
                if payout.tentatives < len(PayoutTransferHandler.RETRY_DELAYS):
                    delay = PayoutTransferHandler.RETRY_DELAYS[payout.tentatives - 1]
                    payout.prochaine_tentative = timezone.now() + timedelta(seconds=delay)
                    payout.save()
                    logger.warning(f"Payout {payout.commande.numero} échoué. Réessai dans {delay}s. Raison: {message}")
                    return False, f"Réessai programmé dans {delay}s"
                else:
                    # Abandon après max tentatives
                    payout.statut = Payout.Statut.ECHOUE
                    payout.save()
                    PayoutTransferHandler._notifier_echec_vendeur(payout, message)
                    logger.error(f"Payout {payout.commande.numero} abandon après 5 tentatives: {message}")
                    return False, f"Payout abandonnée après 5 tentatives: {message}"
        
        except Exception as e:
            # Exception non prévue - log et réessai
            erreur = f"{type(e).__name__}: {str(e)}"
            payout.ajouter_log(payout.tentatives, 'exception', erreur)
            logger.exception(f"Exception dans transfert payout {payout.commande.numero}: {erreur}")
            
            # Programmer réessai
            if payout.tentatives < len(PayoutTransferHandler.RETRY_DELAYS):
                delay = PayoutTransferHandler.RETRY_DELAYS[payout.tentatives - 1]
                payout.prochaine_tentative = timezone.now() + timedelta(seconds=delay)
            else:
                payout.statut = Payout.Statut.ECHOUE
                PayoutTransferHandler._notifier_echec_vendeur(payout, erreur)
            
            payout.save()
            return False, f"Exception: {erreur}"
    
    @staticmethod
    def _detect_transfer_method(payout):
        """Détecte la meilleure méthode de transfert basée sur le payout."""
        # Si une méthode est déjà définie, l'utiliser
        if payout.methode_transfert:
            return payout.methode_transfert
        
        # Récupérer le paiement associé pour voir l'opérateur
        if payout.paiement and hasattr(payout.paiement, 'operateur'):
            if payout.paiement.operateur == 'orange_money':
                return 'orange_money'
            elif payout.paiement.operateur == 'wave':
                return 'wave'
            elif payout.paiement.operateur == 'moov_money':
                return 'moov_money'
        
        # Par défaut Orange Money (opérateur le plus courant au Mali)
        return 'orange_money'
    
    @staticmethod
    def _transfer_orange_money(payout):
        """Effectue un transfert via Orange Money Mali."""
        try:
            if not payout.destination:
                return False, "Numéro de téléphone Orange Money manquant"
            
            token = PaiementService._get_orange_token()
            if not token:
                return False, "Impossible d'obtenir le token Orange"
            
            # Normaliser le numéro
            tel = payout.destination.replace('+', '').replace(' ', '')
            if not tel.startswith('223'):
                tel = f"223{tel[-8:]}"
            
            reference = f"PAYOUT-{payout.id.hex[:8].upper()}"
            
            payload = {
                'merchant_reference': reference,
                'phone': tel,
                'amount': int(payout.montant_net),
                'currency': 'XOF',
                'description': f"Payout AgriShop - Commande {payout.commande.numero}",
            }
            
            response = requests.post(
                f"{settings.ORANGE_BASE_URL}/transfer",
                json=payload,
                headers={'Authorization': f'Bearer {token}'},
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            ref_externe = data.get('transaction_id', reference)
            payout.reference_externe = ref_externe
            return True, f"Transfert Orange Money initié: {ref_externe}"
        
        except requests.RequestException as e:
            return False, f"Erreur Orange Money API: {str(e)}"
        except Exception as e:
            return False, f"Erreur transfert Orange Money: {str(e)}"
    
    @staticmethod
    def _transfer_wave(payout):
        """Effectue un transfert via Wave Mali."""
        try:
            if not payout.destination:
                return False, "Numéro de téléphone Wave manquant"
            
            tel = payout.destination.replace('+', '').replace(' ', '')
            reference = f"PAYOUT-{payout.id.hex[:8].upper()}"
            
            payload = {
                'amount': int(payout.montant_net),
                'currency': 'XOF',
                'phone': tel,
                'merchant_reference': reference,
                'description': f"Payout AgriShop - Commande {payout.commande.numero}",
            }
            
            response = requests.post(
                f"{settings.WAVE_BASE_URL}/transfers",
                json=payload,
                headers={'Authorization': f"Bearer {settings.WAVE_API_KEY}"},
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            ref_externe = data.get('id', reference)
            payout.reference_externe = ref_externe
            return True, f"Transfert Wave initié: {ref_externe}"
        
        except requests.RequestException as e:
            return False, f"Erreur Wave API: {str(e)}"
        except Exception as e:
            return False, f"Erreur transfert Wave: {str(e)}"
    
    @staticmethod
    def _transfer_moov_money(payout):
        """Effectue un transfert via Moov Money (Flooz)."""
        try:
            if not payout.destination:
                return False, "Numéro de téléphone Moov Money manquant"
            
            tel = payout.destination.replace('+', '').replace(' ', '')
            if not tel.startswith('223'):
                tel = f"223{tel[-8:]}"
            
            reference = f"PAYOUT-{payout.id.hex[:8].upper()}"
            
            payload = {
                'msisdn': tel,
                'amount': int(payout.montant_net),
                'external_id': reference,
                'description': f"Payout AgriShop - {payout.commande.numero}",
                'username': settings.MOOV_USERNAME,
                'password': settings.MOOV_PASSWORD,
            }
            
            response = requests.post(
                f"{settings.MOOV_BASE_URL}/payout",
                json=payload,
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            ref_externe = data.get('transaction_id', reference)
            payout.reference_externe = ref_externe
            return True, f"Transfert Moov Money initié: {ref_externe}"
        
        except requests.RequestException as e:
            return False, f"Erreur Moov Money API: {str(e)}"
        except Exception as e:
            return False, f"Erreur transfert Moov Money: {str(e)}"
    
    @staticmethod
    def _transfer_iban(payout):
        """Effectue un transfert bancaire (IBAN) - placer en file d'attente pour traitement manuel."""
        try:
            if not payout.destination:
                return False, "Compte IBAN manquant"
            
            # Validation IBAN simple
            if not payout.destination.startswith('ML'):
                return False, "IBAN Mali invalide (doit commencer par ML)"
            
            # Pour les IBAN, on stocke le transfert en file d'attente
            # et on envoie un message à l'admin pour traitement manuel
            reference = f"IBAN-{payout.id.hex[:8].upper()}"
            payout.reference_externe = reference
            
            # Envoyer un SMS/notification à l'admin pour traiter le virement
            PayoutTransferHandler._notifier_admin_iban(payout)
            
            return True, f"Virement IBAN mis en file d'attente: {reference}"
        
        except Exception as e:
            return False, f"Erreur transfert IBAN: {str(e)}"
    
    @staticmethod
    def _notifier_succes_vendeur(payout):
        """Notifie le vendeur que son payout a été reçu."""
        try:
            vendeur = payout.commande.client.user if hasattr(payout.commande.client, 'user') else None
            if not vendeur:
                return
            
            from agroshop.apps.notifications.service import envoyer_notification
            message = (
                f"✅ Payout reçu!\n\n"
                f"Montant: {int(payout.montant_net):,} FCFA\n"
                f"Commande: {payout.commande.numero}\n"
                f"Référence: {payout.reference_externe}\n"
                f"Methode: {payout.get_methode_transfert_display()}\n\n"
                f"Merci de votre confiance AgriShop!"
            )
            envoyer_notification(vendeur, "Payout reçu", message)
            logger.info(f"Notification payout réussi envoyée à {vendeur.username}")
        except Exception as e:
            logger.warning(f"Impossible d'envoyer notification réussite payout: {e}")
    
    @staticmethod
    def _notifier_echec_vendeur(payout, raison):
        """Notifie le vendeur qu'il y a un problème avec son payout."""
        try:
            vendeur = payout.commande.client.user if hasattr(payout.commande.client, 'user') else None
            if not vendeur:
                return
            
            from agroshop.apps.notifications.service import envoyer_notification
            message = (
                f"⚠️ Problème avec votre payout\n\n"
                f"Montant: {int(payout.montant_net):,} FCFA\n"
                f"Commande: {payout.commande.numero}\n"
                f"Raison: {raison}\n\n"
                f"Notre équipe intervient. Nous vous contacterons bientôt."
            )
            envoyer_notification(vendeur, "Problème payout", message)
            logger.info(f"Notification payout échoué envoyée à {vendeur.username}")
        except Exception as e:
            logger.warning(f"Impossible d'envoyer notification échec payout: {e}")
    
    @staticmethod
    def _notifier_admin_iban(payout):
        """Notifie l'admin qu'un virement IBAN attend traitement."""
        try:
            from django.contrib.auth import get_user_model
            User = get_user_model()
            admins = User.objects.filter(is_staff=True, is_superuser=True)
            
            from agroshop.apps.notifications.service import envoyer_notification
            message = (
                f"📋 Virement IBAN à traiter\n\n"
                f"Montant: {int(payout.montant_net):,} FCFA\n"
                f"Compte: {payout.destination}\n"
                f"Commande: {payout.commande.numero}\n"
                f"Vendeur: {payout.commande.client.nom_complet if hasattr(payout.commande.client, 'nom_complet') else 'N/A'}\n"
                f"Référence: {payout.reference_externe}"
            )
            
            for admin in admins:
                envoyer_notification(admin, "Virement IBAN à traiter", message)
            
            logger.info(f"Notification virement IBAN envoyée à {admins.count()} admins")
        except Exception as e:
            logger.warning(f"Impossible d'envoyer notification IBAN à l'admin: {e}")
