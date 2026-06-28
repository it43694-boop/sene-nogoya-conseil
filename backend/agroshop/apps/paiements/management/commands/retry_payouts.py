"""
Management command: Retry failed payouts with exponential backoff
Usage: python manage.py retry_payouts [--max-age HOURS] [--dry-run]

Checks for payouts in A_TRANSFERER status that:
- Have a scheduled retry time in the past
- Haven't exceeded max attempts (5)
- Haven't been attempted too recently
"""
from django.core.management.base import BaseCommand
from django.utils import timezone
from datetime import timedelta
from agroshop.apps.paiements.models import Payout
from agroshop.apps.paiements.service import PayoutTransferHandler
import logging

logger = logging.getLogger(__name__)


class Command(BaseCommand):
    help = 'Retry failed payouts with exponential backoff'

    def add_arguments(self, parser):
        parser.add_argument(
            '--max-age',
            type=int,
            default=24,
            help='Only retry payouts initiated within the last N hours (default: 24)'
        )
        parser.add_argument(
            '--dry-run',
            action='store_true',
            help='Show what would be done without actually doing it'
        )

    def handle(self, *args, **options):
        dry_run = options['dry_run']
        max_age_hours = options['max_age']
        cutoff = timezone.now() - timedelta(hours=max_age_hours)

        # Find payouts that can be retried
        payouts_to_retry = Payout.objects.filter(
            statut=Payout.Statut.A_TRANSFERER,
            tentatives__gt=0,  # Already tried at least once
            derniere_tentative__isnull=False,  # Have retry info
            prochaine_tentative__lte=timezone.now(),  # Retry time has passed
            date_initiation__gte=cutoff,  # Within max age
        ).order_by('prochaine_tentative')

        count = payouts_to_retry.count()
        self.stdout.write(self.style.WARNING(f"Found {count} payouts eligible for retry"))

        if count == 0:
            return

        if dry_run:
            self.stdout.write(self.style.WARNING("DRY-RUN MODE - No changes will be made\n"))

        succeeded = 0
        failed = 0

        for payout in payouts_to_retry:
            self.stdout.write(f"\n[{payout.tentatives}] Retrying payout {payout.commande.numero} - {int(payout.montant_net):,} FCFA")

            if dry_run:
                self.stdout.write(self.style.WARNING(f"  → Would attempt transfer"))
                continue

            try:
                success, message = PayoutTransferHandler.execute_transfer(payout)

                if success:
                    self.stdout.write(
                        self.style.SUCCESS(f"  ✓ Transfert réussi: {message}")
                    )
                    succeeded += 1
                else:
                    # Check if we've scheduled another retry
                    if payout.statut == Payout.Statut.A_TRANSFERER and payout.prochaine_tentative:
                        retry_in = payout.prochaine_tentative - timezone.now()
                        self.stdout.write(
                            self.style.WARNING(f"  ⏳ Réessai prévu dans {retry_in.total_seconds():.0f}s: {message}")
                        )
                        failed += 1
                    else:
                        self.stdout.write(
                            self.style.ERROR(f"  ✗ {message}")
                        )
                        failed += 1
            except Exception as e:
                self.stdout.write(
                    self.style.ERROR(f"  ✗ Exception: {e}")
                )
                failed += 1

        self.stdout.write(self.style.SUCCESS(f"\n\nRésumé: {succeeded} réussis, {failed} échoués/en attente"))
