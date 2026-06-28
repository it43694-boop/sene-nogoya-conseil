"""
AGROSHOP MALI — Modèles Paiements
Enregistrement et suivi des transactions Mobile Money.
"""
from django.conf import settings
from django.db import models
import uuid


class Paiement(models.Model):
    """Enregistrement d'une transaction de paiement (escrow)"""

    class Statut(models.TextChoices):
        INITIE = 'initie', 'Initié (en attente client)'
        EN_ATTENTE = 'en_attente', 'En attente confirmation opérateur'
        CONFIRME = 'confirme', 'Confirmé (paiement reçu)'
        ECHOUE = 'echoue', 'Échoué'
        ANNULE = 'annule', 'Annulé'
        REMBOURSE = 'rembourse', 'Remboursé'

    class Operateur(models.TextChoices):
        ORANGE_MONEY = 'orange_money', 'Orange Money Mali'
        WAVE = 'wave', 'Wave Mali'
        MOOV_MONEY = 'moov_money', 'Moov Money (Flooz)'
        ESPECES = 'especes', 'Espèces (boutique)'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    commande = models.ForeignKey(
        'commandes.Commande', on_delete=models.CASCADE, related_name='paiements'
    )
    operateur = models.CharField(max_length=20, choices=Operateur.choices)
    statut = models.CharField(max_length=15, choices=Statut.choices, default=Statut.INITIE)

    # Escrow accounting: paiement reçu, commissions, net pour vendeur
    montant_client = models.DecimalField(max_digits=12, decimal_places=0, help_text="Montant reçu du client (FCFA)")
    commission_plateforme = models.DecimalField(max_digits=10, decimal_places=0, default=0, help_text="Commission retenue par la plateforme (FCFA)")
    montant_net_vendeur = models.DecimalField(max_digits=12, decimal_places=0, default=0, help_text="Montant net pour le vendeur (FCFA)")
    devise = models.CharField(max_length=3, default='XOF')

    reference_interne = models.CharField(max_length=100, unique=True,
                                          help_text="Notre référence envoyée à l'opérateur")
    transaction_id_operateur = models.CharField(max_length=200, blank=True,
                                                 help_text="ID donné par l'opérateur après paiement")

    telephone_payeur = models.CharField(max_length=15)
    url_paiement = models.URLField(blank=True, help_text="URL de redirection vers la page de paiement")
    donnees_webhook = models.JSONField(null=True, blank=True,
                                       help_text="Données brutes reçues de l'opérateur")

    date_initiation = models.DateTimeField(auto_now_add=True)
    date_confirmation = models.DateTimeField(null=True, blank=True)
    date_expiration = models.DateTimeField(null=True, blank=True,
                                            help_text="Expiration de la session de paiement")
    
    notes = models.TextField(blank=True, help_text="Notes internes sur le paiement")

    class Meta:
        ordering = ['-date_initiation']
        verbose_name = 'Paiement'

    def __str__(self):
        return f"{self.commande.numero} | {self.get_operateur_display()} | Client:{int(self.montant_client):,} | Commission:{int(self.commission_plateforme):,} | Net:{int(self.montant_net_vendeur):,} FCFA | {self.get_statut_display()}"


class Payout(models.Model):
    """Enregistrement d'un payout vers le vendeur après paiement client (escrow).
    Linked to Paiement pour traçabilité comptable.
    """

    class Statut(models.TextChoices):
        INITIE = 'initie', 'Initié (paiement client confirmé)'
        A_TRANSFERER = 'a_transferer', 'À transférer (prêt pour payout)'
        TRANSFERE = 'transfere', 'Transféré (payout exécuté)'
        ECHOUE = 'echoue', 'Échoué'
        ANNULE = 'annule', 'Annulé'

    commande = models.ForeignKey(
        'commandes.Commande', on_delete=models.CASCADE, related_name='payouts'
    )
    paiement = models.ForeignKey(
        'Paiement', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='payouts', help_text='Lien au paiement client pour traçabilité'
    )
    vendeur = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='payouts',
        help_text='Vendeur ou compte destinataire du payout'
    )
    statut = models.CharField(
        max_length=20,
        choices=Statut.choices,
        default=Statut.INITIE,
    )
    montant_brut = models.DecimalField(max_digits=12, decimal_places=0, help_text='Montant brut en FCFA')
    commission_plateforme = models.DecimalField(max_digits=10, decimal_places=0, default=0, help_text='Commission retenue')
    montant_net = models.DecimalField(max_digits=12, decimal_places=0, default=0, help_text='Montant net à payer')
    devise = models.CharField(max_length=3, default='XOF')
    destination = models.CharField(
        max_length=120,
        blank=True,
        help_text='Téléphone ou compte du vendeur pour le transfert'
    )
    reference_externe = models.CharField(max_length=120, blank=True)
    message = models.TextField(blank=True)
    date_initiation = models.DateTimeField(auto_now_add=True)
    date_confirmation = models.DateTimeField(null=True, blank=True)
    date_paiement = models.DateTimeField(null=True, blank=True)
    
    # Suivi des transferts réels
    methode_transfert = models.CharField(
        max_length=20,
        choices=[
            ('orange_money', 'Orange Money Mali'),
            ('wave', 'Wave Mali'),
            ('moov_money', 'Moov Money (Flooz)'),
            ('iban', 'Virement bancaire (IBAN)'),
            ('especes', 'Espèces (retrait manuel)'),
        ],
        blank=True,
        help_text='Méthode de transfert au vendeur'
    )
    tentatives = models.IntegerField(default=0, help_text='Nombre de tentatives effectuées')
    derniere_tentative = models.DateTimeField(null=True, blank=True, help_text='Timestamp de la dernière tentative')
    prochaine_tentative = models.DateTimeField(null=True, blank=True, help_text='Timestamp du prochain réessai (backoff exponentiel)')
    logs_transfert = models.JSONField(
        default=list, blank=True,
        help_text='Logs détaillés de chaque tentative de transfert [{"timestamp": ..., "tentative": N, "statut": ..., "raison": ...}]'
    )

    class Meta:
        ordering = ['-date_initiation']
        verbose_name = 'Payout'
        indexes = [
            models.Index(fields=['statut', 'prochaine_tentative']),  # Pour les réessais
            models.Index(fields=['commande', 'statut']),
        ]

    def __str__(self):
        return f"Payout {self.commande.numero} | Brut:{int(self.montant_brut):,} | Commission:{int(self.commission_plateforme):,} | Net:{int(self.montant_net):,} FCFA | {self.get_statut_display()}"
    
    def peut_etre_retente(self):
        """Vérifie si ce payout peut être retenté."""
        from django.utils import timezone
        if self.statut != self.Statut.A_TRANSFERER:
            return False
        if self.tentatives >= 5:  # Max 5 tentatives
            return False
        if self.prochaine_tentative and self.prochaine_tentative > timezone.now():
            return False  # Pas encore temps de retenter
        return True
    
    def ajouter_log(self, tentative, statut, raison=''):
        """Enregistre une tentative de transfert dans les logs."""
        from django.utils import timezone
        if not isinstance(self.logs_transfert, list):
            self.logs_transfert = []
        self.logs_transfert.append({
            'timestamp': timezone.now().isoformat(),
            'tentative': tentative,
            'statut': statut,
            'raison': raison,
        })
        self.save()


class AuditEntry(models.Model):
    """Entrée d'audit métier pour tracer les actions importantes (paiements, payouts, webhooks)."""
    actor = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True
    )
    action = models.CharField(max_length=120)
    object_type = models.CharField(max_length=80, blank=True)
    object_id = models.CharField(max_length=80, blank=True)
    data = models.JSONField(default=dict, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-timestamp']
        verbose_name = 'Audit Entry'

    def __str__(self):
        return f"{self.timestamp.isoformat()} | {self.action} | {self.object_type}:{self.object_id}"
