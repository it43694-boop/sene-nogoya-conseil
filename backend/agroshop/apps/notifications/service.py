"""
AGROSHOP MALI — Service de notifications
SMS via Africa's Talking · Messages en français et bambara
"""
import africastalking
import logging
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

# Initialisation Africa's Talking
africastalking.initialize(
    username=settings.AT_USERNAME,
    api_key=settings.AT_API_KEY
)
sms_service = africastalking.SMS


# ============================================================
# MESSAGES BILINGUES (Français + Bambara)
# ============================================================

MESSAGES = {
    'confirmation_commande': {
        'fr': (
            "AgriShop Mali ✓\n"
            "Commande {numero} confirmée !\n"
            "Total : {montant} FCFA\n"
            "Livraison : {delai}\n"
            "Suivi : agroshop.ml/cmd/{numero}"
        ),
        'bm': (
            "AgriShop Mali ✓\n"
            "I ka sariya {numero} dafalen don!\n"
            "Hakili : {montant} FCFA\n"
            "agroshop.ml/cmd/{numero}"
        ),
    },
    'paiement_recu': {
        'fr': (
            "AgriShop Mali 💚\n"
            "Paiement reçu : {montant} FCFA\n"
            "Commande {numero} en préparation.\n"
            "Vous gagnez {points} points fidélité !"
        ),
        'bm': (
            "AgriShop Mali 💚\n"
            "Wari {montant} FCFA sɔrɔlen don.\n"
            "Sariya {numero} labɛnna."
        ),
    },
    'expedition': {
        'fr': (
            "AgriShop Mali 🚚\n"
            "Votre commande {numero} est en route !\n"
            "Arrivée prévue : {date}\n"
            "Contact livreur : {tel_livreur}"
        ),
        'bm': (
            "AgriShop Mali 🚚\n"
            "I ka sariya {numero} bɛ na.\n"
            "A bɛ se i fɛ {date}."
        ),
    },
    'livraison': {
        'fr': (
            "AgriShop Mali ✅\n"
            "Commande {numero} livrée !\n"
            "Merci pour votre confiance.\n"
            "Évaluez votre achat : agroshop.ml/avis/{numero}"
        ),
        'bm': (
            "AgriShop Mali ✅\n"
            "Sariya {numero} tɔgɔsɔrɔlen don!\n"
            "Aw ni ce."
        ),
    },
    'alerte_stock_vendeur': {
        'fr': (
            "⚠️ AgriShop ALERTE STOCK\n"
            "Produit : {produit}\n"
            "Stock restant : {stock} {unite}\n"
            "Seuil d'alerte : {seuil}\n"
            "Réapprovisionner maintenant !"
        ),
    },
    'rappel_pre_hivernage': {
        'fr': (
            "AgriShop Mali 🌱\n"
            "La saison de l'hivernage approche !\n"
            "Vos semences {cultures} sont disponibles.\n"
            "Commandez maintenant avant la pénurie.\n"
            "agroshop.ml | Arrêtez les SMS : STOP"
        ),
        'bm': (
            "AgriShop Mali 🌱\n"
            "Saniya waati bɛ na !\n"
            "I ka jiridenw {cultures} sɔrɔla.\n"
            "agroshop.ml"
        ),
    },
    'rappel_contre_saison': {
        'fr': (
            "AgriShop Mali 🥬\n"
            "La saison sèche : c'est le moment du maraîchage !\n"
            "Semences tomate, oignon, chou disponibles.\n"
            "Matériel d'irrigation en stock.\n"
            "agroshop.ml | STOP pour se désabonner"
        ),
    },
    'points_fidelite': {
        'fr': (
            "AgriShop Mali ⭐\n"
            "Vous avez {points} points fidélité\n"
            "= {valeur} FCFA de réduction à utiliser !\n"
            "agroshop.ml/fidelite"
        ),
    },
    'bienvenue': {
        'fr': (
            "Bienvenue chez AgriShop Mali ! 🌱\n"
            "Bonjour {nom},\n"
            "Votre compte est créé.\n"
            "Code client : {code}\n"
            "Boutique : agroshop.ml"
        ),
        'bm': (
            "AgriShop Mali i bisimila! 🌱\n"
            "I tɔgɔ ye {nom} ye.\n"
            "Sariyaden : {code}\n"
            "agroshop.ml"
        ),
    },
    'onboarding_email': {
        'fr': (
            "Bienvenue chez AgriShop Mali !\n"
            "Votre compte est activé et vous pouvez commander dès maintenant.\n"
            "Accédez à votre espace client : {site_url}/client\n"
            "Découvrez nos produits saisonniers et gagnez des points fidélité."
        ),
    },
    'panier_abandonne_24h': {
        'fr': (
            "Votre panier AgriShop vous attend \n"
            "Il y a 24h, vous avez ajouté des produits à votre panier.\n"
            "Finalisez votre commande avant que les stocks ne changent : {site_url}/panier\n"
            "Besoin d’aide ? Contactez-nous au +223..."
        ),
    },
    'panier_abandonne_48h': {
        'fr': (
            "Dernier rappel : votre panier AgriShop\n"
            "Votre panier est toujours en attente depuis 48h.\n"
            "Revenez maintenant pour ne pas perdre vos produits et profitez de nos offres.\n"
            "{site_url}/panier"
        ),
    },
    'upsell_achat': {
        'fr': (
            "Merci pour votre achat chez AgriShop Mali !\n"
            "Voici des produits qui complètent votre commande :\n"
            "{produits}\n"
            "Voir les recommandations : {site_url}/recommandations"
        ),
    },
    'reengagement_30j': {
        'fr': (
            "Vous nous manquez chez AgriShop Mali !\n"
            "Cela fait plus de 30 jours depuis votre dernier achat.\n"
            "Profitez d’une sélection de produits adaptés à vos cultures.\n"
            "{site_url}/offres"
        ),
    },
    'newsletter_segmentee': {
        'fr': (
            "Bonjour {nom},\n"
            "Découvrez nos nouveautés adaptées à {segment} :\n"
            "{message}\n"
            "{site_url}"
        ),
    },
    'annulation_commande': {
        'fr': (
            "AgriShop Mali ⚠️\n"
            "Votre commande {numero} a été annulée car le paiement n'a pas été reçu dans les délais.\n"
            "Contact : it43694@gmail.com"
        ),
        'bm': (
            "AgriShop Mali ⚠️\n"
            "Sariya {numero} bɛ annule ka wari ɲɛ fɛ waati la.\n"
            "Contact : it43694@gmail.com"
        ),
    },
    'parrainage_succes': {
        'fr': (
            "AgriShop Mali ⭐\n"
            "{nouveau_client} vient de s'inscrire grâce à vous !\n"
            "Vous gagnez 50 points fidélité bonus.\n"
            "Solde : {total_points} points"
        ),
    },
}


def _formater_telephone_mali(telephone):
    """Normalise un numéro malien en format international +223XXXXXXXX"""
    tel = str(telephone).strip().replace(' ', '').replace('-', '')
    if tel.startswith('+223'):
        return tel
    if tel.startswith('223'):
        return f"+{tel}"
    if len(tel) == 8:
        return f"+223{tel}"
    return tel


def envoyer_sms(telephone, message, expediteur='AgriShop'):
    """
    Envoie un SMS via Africa's Talking.
    Gère automatiquement les erreurs et loggue tout.
    """
    tel_formate = _formater_telephone_mali(telephone)

    try:
        response = sms_service.send(
            message=message,
            recipients=[tel_formate],
            sender_id=expediteur
        )
        logger.info(f"SMS envoyé à {tel_formate}: {response}")
        return True
    except Exception as e:
        logger.error(f"Erreur SMS vers {tel_formate}: {e}")
        return False


def envoyer_sms_vendeur(message):
    """Envoie une alerte SMS au numéro du vendeur (toi)"""
    tel_vendeur = settings.TEL_VENDEUR
    envoyer_sms(tel_vendeur, message, expediteur='AgriShop')


def _get_message(cle, langue, **kwargs):
    """Récupère et formate un message selon la langue du client"""
    messages = MESSAGES.get(cle, {})
    template = messages.get(langue) or messages.get('fr', '')
    try:
        return template.format(**kwargs)
    except KeyError:
        return template


def _send_email(subject, body, recipient, reply_to=None, from_email=None):
    """Envoie un e-mail si le backend est configuré.

    Essaye d'envoyer avec `from_email` si fourni (par ex. l'adresse du client).
    En cas d'échec lié au SMTP, retombe sur `DEFAULT_FROM_EMAIL` et renvoie True/False.
    """
    if not recipient:
        return False

    from django.core.mail import EmailMessage
    from django.conf import settings

    if not getattr(settings, 'EMAIL_BACKEND', None):
        logger.warning('Aucun EMAIL_BACKEND configuré — e-mail non envoyé à %s', recipient)
        return False

    default_from = getattr(settings, 'DEFAULT_FROM_EMAIL', 'no-reply@agroshop.ml')
    # Choisir l'expéditeur demandé ou le défaut
    from_email_used = from_email or default_from

    try:
        message = EmailMessage(subject, body, from_email_used, [recipient], reply_to=reply_to or [])
        message.send(fail_silently=False)
        logger.info('E-mail envoyé à %s (from=%s): %s', recipient, from_email_used, subject)
        return True
    except Exception as e:
        logger.exception('Erreur envoi e-mail à %s (from=%s): %s', recipient, from_email_used, e)
        # Si on a tenté d'envoyer avec l'adresse du client, réessayer avec l'expéditeur par défaut
        if from_email and from_email_used != default_from:
            try:
                fallback_msg = EmailMessage(subject, body, default_from, [recipient], reply_to=reply_to or [])
                fallback_msg.send(fail_silently=False)
                logger.info('E-mail envoyé à %s avec expéditeur de secours %s: %s', recipient, default_from, subject)
                return True
            except Exception as e2:
                logger.exception('Échec envoi fallback à %s: %s', recipient, e2)
                return False
        return False


def envoyer_support_request(payload):
    """Envoie une demande de support vers l'adresse support dédiée."""
    if not payload or not payload.get('message'):
        return False

    from django.conf import settings

    support_recipient = getattr(settings, 'SUPPORT_EMAIL', 'it43694@gmail.com')
    sujet = payload.get('sujet') or 'Demande de support AgroShop'
    nom = payload.get('nom', 'Utilisateur AgroShop').strip() or 'Utilisateur AgroShop'
    email = payload.get('email', '').strip() or 'Non fourni'
    telephone = payload.get('telephone', '').strip() or 'Non fourni'
    support_type = payload.get('support_type', 'autre')
    contexte = payload.get('contexte', '').strip()
    message = payload.get('message', '').strip()

    body_lines = [
        f"Type de demande : {support_type}",
        f"Nom : {nom}",
        f"Email : {email}",
        f"Téléphone : {telephone}",
        '',
        'Message :',
        message,
    ]
    if contexte:
        body_lines.extend(['', 'Contexte :', contexte])

    body = '\n'.join(body_lines)
    reply_to = [email] if email != 'Non fourni' else []
    from_email_param = email if email != 'Non fourni' else None
    return _send_email(sujet, body, support_recipient, reply_to=reply_to, from_email=from_email_param)


def envoyer_email(client, cle, sujet, **kwargs):
    """Envoie un e-mail à un client en respectant ses préférences si disponibles."""
    if not getattr(client, 'email', None):
        return False
    if getattr(client, 'accepte_email', True) is False:
        return False

    body = _get_message(cle, getattr(client, 'langue_preferee', 'fr'), **kwargs)
    return _send_email(sujet, body, client.email)


def envoyer_onboarding_email(client):
    return envoyer_email(
        client,
        'onboarding_email',
        'Bienvenue chez AgriShop Mali',
        site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
    )


def envoyer_panier_abandonne_email(commande, stade):
    client = commande.client
    if not getattr(client, 'email', None):
        return False
    cle = 'panier_abandonne_24h' if stade == '24h' else 'panier_abandonne_48h'
    sujet = 'Votre panier AgriShop est toujours en attente'
    return envoyer_email(
        client,
        cle,
        sujet,
        site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
    )


def envoyer_upsell_email(commande):
    client = commande.client
    if not getattr(client, 'email', None):
        return False

    from agroshop.apps.produits.models import Produit

    ids_achetes = [ligne.produit_id for ligne in commande.lignes.all()]
    categories = commande.lignes.values_list('produit__categorie', flat=True).distinct()
    suggestions = Produit.objects.filter(
        actif=True,
        categorie_id__in=categories
    ).exclude(id__in=ids_achetes).order_by('-en_vedette', '-quantite_stock')[:3]

    produits = '\n'.join([f"- {p.nom} ({int(p.prix_unitaire):,} FCFA)" for p in suggestions]) or f"Découvrez nos produits sur {getattr(settings, 'SITE_URL', 'https://agroshop.ml')}"
    return envoyer_email(
        client,
        'upsell_achat',
        'Merci pour votre achat — découvrez des compléments',
        produits=produits,
        site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
    )


def envoyer_reengagement_email(client):
    if not getattr(client, 'email', None):
        return False
    return envoyer_email(
        client,
        'reengagement_30j',
        'Nous vous aidons à préparer votre prochaine récolte',
        site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
    )


def envoyer_newsletter_segmentee(clients, segment, message):
    envoyes = 0
    for client in clients:
        if not getattr(client, 'email', None):
            continue
        if envoyer_email(
            client,
            'newsletter_segmentee',
            f'Newsletter AgriShop — {segment}',
            nom=client.nom_complet.split()[0],
            segment=segment,
            message=message,
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        ):
            envoyes += 1
    return envoyes


def envoyer_push_offre(titre, message, utilisateur=None):
    """Stub sécurisé pour push notifications côté frontend / service worker."""
    logger.info('Push notification prévue: %s - %s', titre, message)
    return False


# ============================================================
# NOTIFICATIONS MÉTIER
# ============================================================

def envoyer_confirmation_commande(commande):
    """SMS de confirmation après validation de la commande"""
    client = commande.client
    delai_map = {
        'bamako': 'demain',
        'sikasso': 'dans 2-3 jours',
        'segou': 'dans 2-3 jours',
        'mopti': 'dans 4-5 jours',
        'kayes': 'dans 4-5 jours',
        'gao': 'dans 5-7 jours',
    }
    delai = delai_map.get(client.region, 'sous 5-7 jours')

    msg = _get_message(
        'confirmation_commande',
        client.langue_preferee,
        numero=commande.numero,
        montant=f"{int(commande.montant_total):,}".replace(',', ' '),
        delai=delai
    )

    if client.accepte_sms:
        envoyer_sms(client.telephone, msg)

    if getattr(client, 'accepte_email', True):
        envoyer_email(
            client,
            'confirmation_commande',
            f'Commande {commande.numero} confirmée',
            numero=commande.numero,
            montant=f"{int(commande.montant_total):,}".replace(',', ' '),
            delai=delai,
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        )


def envoyer_annulation_commande(commande):
    """SMS informant le client que sa commande a été annulée (pas de paiement)."""
    client = commande.client
    if client.accepte_sms:
        msg = _get_message(
            'annulation_commande',
            client.langue_preferee,
            numero=commande.numero
        )
        envoyer_sms(client.telephone, msg)

    if getattr(client, 'accepte_email', True):
        envoyer_email(
            client,
            'annulation_commande',
            f'Commande {commande.numero} annulée',
            numero=commande.numero,
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        )


def envoyer_confirmation_paiement(commande):
    """SMS après réception du paiement"""
    client = commande.client
    msg = _get_message(
        'paiement_recu',
        client.langue_preferee,
        numero=commande.numero,
        montant=f"{int(commande.montant_total):,}".replace(',', ' '),
        points=commande.points_gagnes
    )

    if client.accepte_sms:
        envoyer_sms(client.telephone, msg)

    if getattr(client, 'accepte_email', True):
        envoyer_email(
            client,
            'paiement_recu',
            f'Paiement reçu pour la commande {commande.numero}',
            numero=commande.numero,
            montant=f"{int(commande.montant_total):,}".replace(',', ' '),
            points=commande.points_gagnes,
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        )


def envoyer_sms_expedition(commande, tel_livreur=''):
    """SMS lors de l'expédition de la commande"""
    client = commande.client
    from django.utils import timezone
    date_prevue = timezone.now().date()

    msg = _get_message(
        'expedition',
        client.langue_preferee,
        numero=commande.numero,
        date=date_prevue.strftime('%d/%m/%Y'),
        tel_livreur=tel_livreur or 'Non communiqué'
    )

    if client.accepte_sms:
        envoyer_sms(client.telephone, msg)

    if getattr(client, 'accepte_email', True):
        envoyer_email(
            client,
            'expedition',
            f'Votre commande {commande.numero} est en route',
            numero=commande.numero,
            date=date_prevue.strftime('%d/%m/%Y'),
            tel_livreur=tel_livreur or 'Non communiqué',
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        )


def envoyer_confirmation_livraison(commande):
    """SMS de confirmation de livraison"""
    client = commande.client
    msg = _get_message(
        'livraison',
        client.langue_preferee,
        numero=commande.numero
    )

    if client.accepte_sms:
        envoyer_sms(client.telephone, msg)

    if getattr(client, 'accepte_email', True):
        envoyer_email(
            client,
            'livraison',
            f'Commande {commande.numero} livrée',
            numero=commande.numero,
            site_url=getattr(settings, 'SITE_URL', 'https://agroshop.ml')
        )


def envoyer_alerte_stock(produit):
    """
    Alerte SMS au vendeur quand un produit passe sous le seuil.
    Envoyée automatiquement après chaque vente.
    """
    msg = _get_message(
        'alerte_stock_vendeur',
        'fr',
        produit=produit.nom,
        stock=produit.quantite_stock,
        unite=produit.get_unite_display(),
        seuil=produit.seuil_alerte
    )
    envoyer_sms_vendeur(msg)
    logger.warning(f"ALERTE STOCK: {produit.nom} → {produit.quantite_stock} restants")


def envoyer_bienvenue(client):
    """SMS de bienvenue à un nouveau client"""
    msg = _get_message(
        'bienvenue',
        client.langue_preferee,
        nom=client.nom_complet.split()[0],  # Prénom seulement
        code=client.code_client
    )
    envoyer_sms(client.telephone, msg)


def envoyer_notification_parrainage(parrain, nouveau_client):
    """SMS au parrain quand son filleul s'inscrit"""
    msg = _get_message(
        'parrainage_succes',
        parrain.langue_preferee,
        nouveau_client=nouveau_client.nom_complet.split()[0],
        total_points=parrain.points_fidelite
    )
    envoyer_sms(parrain.telephone, msg)


# ============================================================
# CAMPAGNES SMS — Tâches Celery planifiées
# ============================================================

def campagne_pre_hivernage():
    """
    Envoyée automatiquement chaque année le 1er mars.
    Cible : tous les clients actifs avec cultures céréalières.
    """
    from agroshop.apps.clients.models import Client

    clients_cibles = Client.objects.filter(
        accepte_sms=True,
        statut__in=['actif', 'vip']
    ).exclude(cultures_pratiquees=[])

    envoyes = 0
    for client in clients_cibles:
        cultures = client.cultures_pratiquees
        if not cultures:
            continue

        cultures_str = ', '.join(cultures[:3])  # Max 3 cultures dans le SMS

        msg = _get_message(
            'rappel_pre_hivernage',
            client.langue_preferee,
            cultures=cultures_str
        )
        if envoyer_sms(client.telephone, msg):
            envoyes += 1

    logger.info(f"Campagne pré-hivernage : {envoyes} SMS envoyés")
    return envoyes


def campagne_contre_saison():
    """
    Envoyée automatiquement le 1er novembre.
    Cible : clients avec irrigation ou maraîchage.
    """
    from agroshop.apps.clients.models import Client

    clients_cibles = Client.objects.filter(
        accepte_sms=True,
        statut__in=['actif', 'vip']
    ).filter(
        equipement_irrigation=True
    ) | Client.objects.filter(
        accepte_sms=True
    ).filter(
        cultures_pratiquees__contains=['tomate']
    ) | Client.objects.filter(
        accepte_sms=True
    ).filter(
        cultures_pratiquees__contains=['oignon']
    )

    envoyes = 0
    for client in clients_cibles.distinct():
        msg = _get_message('rappel_contre_saison', client.langue_preferee)
        if envoyer_sms(client.telephone, msg):
            envoyes += 1

    logger.info(f"Campagne contre-saison : {envoyes} SMS envoyés")
    return envoyes


def rappel_points_fidelite():
    """
    Rappel mensuel aux clients qui ont des points non utilisés.
    Envoyé le 1er de chaque mois.
    """
    from agroshop.apps.clients.models import Client
    cfg = settings.AGROSHOP['FIDELITE']
    min_pts = cfg['MIN_POINTS_UTILISE']

    clients = Client.objects.filter(
        accepte_sms=True,
        points_fidelite__gte=min_pts
    )

    for client in clients:
        valeur = client.points_fidelite * cfg['VALEUR_POINT']
        msg = _get_message(
            'points_fidelite',
            client.langue_preferee,
            points=client.points_fidelite,
            valeur=f"{valeur:,}".replace(',', ' ')
        )
        envoyer_sms(client.telephone, msg)


# Alias pour compatibilité avec les vues et les tâches
envoyer_rappels_pre_hivernage = campagne_pre_hivernage
envoyer_expedition = envoyer_sms_expedition
envoyer_livraison = envoyer_confirmation_livraison
