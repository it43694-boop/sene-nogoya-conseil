"""
AGROSHOP MALI — Tâches Celery planifiées
Rappels SMS automatiques, alertes stock, nettoyage
"""
from celery import shared_task
from celery.utils.log import get_task_logger
import logging

logger = get_task_logger(__name__)


@shared_task(bind=True, max_retries=3)
def tache_rappels_pre_hivernage(self):
    """
    Lancée automatiquement le 1er mars de chaque année.
    Envoie un SMS à tous les clients actifs pour préparer l'hivernage.
    """
    try:
        from agroshop.apps.notifications.service import envoyer_rappels_pre_hivernage
        nb_envoyes = envoyer_rappels_pre_hivernage()
        logger.info(f"Rappels pré-hivernage terminés: {nb_envoyes} SMS envoyés")
        return f"OK: {nb_envoyes} SMS envoyés"
    except Exception as e:
        logger.error(f"Erreur rappels pré-hivernage: {e}")
        raise self.retry(exc=e, countdown=3600)  # Retry dans 1h


@shared_task(bind=True, max_retries=3)
def tache_alertes_stock_quotidiennes(self):
    """
    Lancée chaque jour à 7h00 heure de Bamako.
    Vérifie les stocks et alerte le vendeur si nécessaire.
    """
    try:
        from agroshop.apps.produits.models import Produit
        from django.db.models import F

        produits_critiques = Produit.objects.filter(
            quantite_stock__lte=F('seuil_alerte'),
            actif=True
        ).order_by('quantite_stock')

        if produits_critiques.exists():
            from agroshop.apps.notifications.service import envoyer_alerte_stock
            for produit in produits_critiques:
                envoyer_alerte_stock(produit)

        logger.info(f"Alertes stock: {produits_critiques.count()} produits critiques signalés")
        return f"OK: {produits_critiques.count()} alertes"
    except Exception as e:
        logger.error(f"Erreur alertes stock: {e}")
        raise self.retry(exc=e, countdown=1800)


@shared_task
def tache_mettre_a_jour_statuts_clients():
    """
    Lancée chaque semaine.
    Met à jour les statuts VIP/Actif/Inactif de tous les clients.
    """
    from agroshop.apps.clients.models import Client
    clients = Client.objects.all()
    for client in clients:
        client.mettre_a_jour_statut()
    logger.info(f"Statuts clients mis à jour: {clients.count()} clients")


@shared_task
def tache_nettoyer_paniers_abandonnes():
    """
    Lancée chaque nuit.
    Supprime les paniers non confirmés depuis plus de 72h.
    """
    from agroshop.apps.commandes.models import Commande
    from django.utils import timezone
    from datetime import timedelta

    limite = timezone.now() - timedelta(hours=72)
    paniers = Commande.objects.filter(statut='panier', date_creation__lt=limite)
    count = paniers.count()
    paniers.delete()
    logger.info(f"Paniers abandonnés supprimés: {count}")
    return f"OK: {count} paniers supprimés"


@shared_task
def tache_envoyer_emails_paniers_abandonnes():
    """
    Envoie des e-mails aux paniers abandonnés à 24h et 48h.
    Utilise le cache pour éviter les doublons.
    """
    from django.core.cache import cache
    from agroshop.apps.commandes.models import Commande
    from agroshop.apps.notifications.service import envoyer_panier_abandonne_email
    from django.utils import timezone
    from datetime import timedelta

    now = timezone.now()
    emails_envoyes = 0

    paniers_24h = Commande.objects.filter(
        statut='panier',
        date_creation__lt=now - timedelta(hours=24),
        date_creation__gte=now - timedelta(hours=48)
    )
    for panier in paniers_24h:
        cache_key = f"agroshop:abandon_cart_24h:{panier.id}"
        if not cache.get(cache_key):
            if envoyer_panier_abandonne_email(panier, '24h'):
                cache.set(cache_key, True, 7 * 24 * 3600)
                emails_envoyes += 1

    paniers_48h = Commande.objects.filter(
        statut='panier',
        date_creation__lt=now - timedelta(hours=48),
        date_creation__gte=now - timedelta(hours=72)
    )
    for panier in paniers_48h:
        cache_key = f"agroshop:abandon_cart_48h:{panier.id}"
        if not cache.get(cache_key):
            if envoyer_panier_abandonne_email(panier, '48h'):
                cache.set(cache_key, True, 7 * 24 * 3600)
                emails_envoyes += 1

    logger.info(f"E-mails paniers abandonnés envoyés: {emails_envoyes}")
    return f"OK: {emails_envoyes} e-mails envoyés"


@shared_task
def tache_reengager_clients_inactifs():
    """
    Envoie un e-mail de relance aux clients sans achat depuis 30 jours.
    """
    from agroshop.apps.clients.models import Client
    from agroshop.apps.notifications.service import envoyer_reengagement_email
    from django.utils import timezone
    from datetime import timedelta

    seuil = timezone.now() - timedelta(days=30)
    clients = Client.objects.filter(
        email__isnull=False,
        email__gt='',
        dernier_achat__lt=seuil
    )
    envoyes = 0
    for client in clients:
        if envoyer_reengagement_email(client):
            envoyes += 1

    logger.info(f"E-mails de relance inactifs envoyés: {envoyes}")
    return f"OK: {envoyes} e-mails envoyés"


@shared_task
def tache_expirer_points_fidelite():
    """
    Expire automatiquement les points fidélité vieux de plus de 12 mois.
    """
    from agroshop.apps.clients.models import Client
    from django.utils import timezone
    from datetime import timedelta

    clients = Client.objects.filter(points_fidelite__gt=0)
    total_expired = 0
    for client in clients:
        expired = client.expirer_points()
        total_expired += expired

    logger.info(f"Points fidélité expirés : {total_expired}")
    return f"OK: {total_expired} points expirés"


@shared_task
def tache_verifier_paiements_en_attente():
    """
    Lancée toutes les 30 minutes.
    Vérifie les paiements EN_ATTENTE dont le webhook n'est pas arrivé.
    Utile pour les zones avec réseau instable au Mali.
    """
    from agroshop.apps.paiements.models import Paiement
    from agroshop.apps.paiements.service import PaiementService
    from django.utils import timezone
    from datetime import timedelta

    # Paiements en attente depuis plus de 5 minutes
    limite = timezone.now() - timedelta(minutes=5)
    paiements = Paiement.objects.filter(
        statut='en_attente',
        date_initiation__lt=limite,
        date_expiration__gt=timezone.now()  # Pas encore expirés
    )

    confirmes = 0
    for paiement in paiements:
        statut = PaiementService.verifier_statut_paiement(str(paiement.id))
        if statut == Paiement.Statut.CONFIRME:
            confirmes += 1

    logger.info(f"Vérification paiements en attente: {confirmes} confirmés sur {paiements.count()}")
    return f"OK: {confirmes}/{paiements.count()} confirmés"


@shared_task
def tache_annuler_commandes_non_payees():
    """
    Annule les commandes confirmées qui n'ont pas été payées au bout de 2 jours.
    - Libère le stock réservé pour chaque ligne
    - Marque la commande comme annulée
    Lancée chaque nuit.
    """
    from agroshop.apps.commandes.models import Commande
    from django.utils import timezone
    from datetime import timedelta

    limite = timezone.now() - timedelta(days=2)
    commandes = Commande.objects.filter(statut=Commande.Statut.CONFIRMEE, date_confirmation__lt=limite)
    count = 0
    for commande in commandes:
        # Libérer le stock réservé
        for ligne in commande.lignes.all():
            try:
                produit = ligne.produit
                produit.stock_reserve = max(0, produit.stock_reserve - ligne.quantite)
                produit.save()
            except Exception:
                # Si produit supprimé ou erreur, continuer
                continue

        commande.statut = Commande.Statut.ANNULEE
        commande.save()
        # Notifier le client de l'annulation si possible
        try:
            from agroshop.apps.notifications.service import envoyer_annulation_commande
            envoyer_annulation_commande(commande)
        except Exception:
            logger.exception(f"Impossible d'envoyer la notification d'annulation pour {commande.numero}")
        count += 1

    logger.info(f"Annulation commandes non payées (>48h): {count}")
    return f"OK: {count} commandes annulées"


# ============================================================
# CONFIGURATION CELERY BEAT — planning des tâches
# Ajouter dans les settings ou via l'admin Django
# ============================================================

CELERY_BEAT_SCHEDULE = {
    # Chaque jour à 7h Bamako
    'alertes-stock-quotidiennes': {
        'task': 'agroshop.tasks.tache_alertes_stock_quotidiennes',
        'schedule': 'crontab(hour=7, minute=0)',
    },
    # Chaque semaine le lundi
    'mise-a-jour-statuts-clients': {
        'task': 'agroshop.tasks.tache_mettre_a_jour_statuts_clients',
        'schedule': 'crontab(day_of_week=1, hour=6, minute=0)',
    },
    # Chaque nuit à 2h
    'nettoyage-paniers-abandonnes': {
        'task': 'agroshop.tasks.tache_nettoyer_paniers_abandonnes',
        'schedule': 'crontab(hour=2, minute=0)',
    },
    # Toutes les 30 minutes
    'verification-paiements-en-attente': {
        'task': 'agroshop.tasks.tache_verifier_paiements_en_attente',
        'schedule': 'crontab(minute="*/30")',
    },
    'envoi-emails-paniers-abandonnes': {
        'task': 'agroshop.tasks.tache_envoyer_emails_paniers_abandonnes',
        'schedule': 'crontab(hour=6, minute=30)',
    },
    'reengagement-clients-inactifs': {
        'task': 'agroshop.tasks.tache_reengager_clients_inactifs',
        'schedule': 'crontab(day_of_week=1, hour=5, minute=0)',
    },
    'expirer-points-fidelite': {
        'task': 'agroshop.tasks.tache_expirer_points_fidelite',
        'schedule': 'crontab(hour=4, minute=0)',
    },
    # Annuler les commandes confirmées non payées au bout de 2 jours (chaque nuit)
    'annulation-commandes-non-payees': {
        'task': 'agroshop.tasks.tache_annuler_commandes_non_payees',
        'schedule': 'crontab(hour=3, minute=30)',
    },
    # Le 1er mars à 8h — rappel pré-hivernage
    'rappels-pre-hivernage': {
        'task': 'agroshop.tasks.tache_rappels_pre_hivernage',
        'schedule': 'crontab(month_of_year=3, day_of_month=1, hour=8, minute=0)',
    },
}
