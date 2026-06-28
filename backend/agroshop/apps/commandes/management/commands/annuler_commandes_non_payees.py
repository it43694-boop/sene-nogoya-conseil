from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
import logging

logger = logging.getLogger(__name__)

class Command(BaseCommand):
    help = 'Annule les commandes confirmées non payées depuis plus de 2 jours et notifie les clients.'

    def handle(self, *args, **options):
        from agroshop.apps.commandes.models import Commande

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
                    continue

            commande.statut = Commande.Statut.ANNULEE
            commande.save()

            # Notifier le client si possible
            try:
                from agroshop.apps.notifications.service import envoyer_annulation_commande
                envoyer_annulation_commande(commande)
            except Exception:
                logger.exception(f"Impossible d'envoyer la notification d'annulation pour {commande.numero}")

            count += 1

        self.stdout.write(self.style.SUCCESS(f"OK: {count} commandes annulées"))
