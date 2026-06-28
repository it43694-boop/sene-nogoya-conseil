"""
AGROSHOP MALI — Modèles Commandes
Cycle de vie complet d'une commande, de la création à la livraison
"""
from django.db import models
from django.core.validators import MinValueValidator
from django.conf import settings
import uuid


class Commande(models.Model):
    """
    Commande client — cœur du système.
    Une commande passe par plusieurs statuts :
    panier → confirmee → payee → preparation → expedition → livre
    """

    class Statut(models.TextChoices):
        PANIER = 'panier', 'Panier (non finalisé)'
        CONFIRMEE = 'confirmee', 'Confirmée (en attente paiement)'
        PAYEE = 'payee', 'Payée (paiement reçu)'
        PREPARATION = 'preparation', 'En préparation'
        EXPEDITION = 'expedition', 'En transit / Expédiée'
        LIVREE = 'livree', 'Livrée'
        ANNULEE = 'annulee', 'Annulée'
        REMBOURSEE = 'remboursee', 'Remboursée'

    class ModeRetrait(models.TextChoices):
        LIVRAISON = 'livraison', 'Livraison à domicile'
        RETRAIT = 'retrait', 'Retrait en boutique (Bamako)'
        POINT_RELAIS = 'point_relais', 'Point relais partenaire'

    # Identifiants
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    numero = models.CharField(max_length=15, unique=True, help_text="Ex: CMD-2024-00145")

    # Relations
    client = models.ForeignKey(
        'clients.Client', on_delete=models.PROTECT, related_name='commandes'
    )

    # Statut
    statut = models.CharField(max_length=15, choices=Statut.choices, default=Statut.PANIER)

    # Montants (tout en FCFA)
    sous_total = models.DecimalField(max_digits=12, decimal_places=0, default=0)
    frais_livraison = models.DecimalField(max_digits=8, decimal_places=0, default=0)
    reduction_points = models.DecimalField(max_digits=8, decimal_places=0, default=0,
                                            help_text="Réduction via points fidélité")
    reduction_promo = models.DecimalField(max_digits=8, decimal_places=0, default=0,
                                           help_text="Réduction via code promo")
    montant_total = models.DecimalField(max_digits=12, decimal_places=0, default=0)

    # Points fidélité utilisés dans cette commande
    points_utilises = models.IntegerField(default=0)
    points_gagnes = models.IntegerField(default=0)

    # Livraison
    mode_retrait = models.CharField(max_length=15, choices=ModeRetrait.choices,
                                    default=ModeRetrait.LIVRAISON)
    adresse_livraison = models.ForeignKey(
        'clients.Adresse', on_delete=models.SET_NULL, null=True, blank=True
    )
    region_livraison = models.CharField(max_length=20, blank=True)
    instructions_livraison = models.TextField(blank=True,
                                               help_text="Instructions spéciales pour le livreur")
    date_livraison_souhaitee = models.DateField(null=True, blank=True)
    date_livraison_effective = models.DateTimeField(null=True, blank=True)

    # Code promo
    code_promo = models.ForeignKey(
        'CodePromo', on_delete=models.SET_NULL, null=True, blank=True
    )

    # Notes
    notes_client = models.TextField(blank=True)
    notes_vendeur = models.TextField(blank=True, help_text="Notes internes")

    # Métadonnées
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    date_confirmation = models.DateTimeField(null=True, blank=True)
    date_paiement = models.DateTimeField(null=True, blank=True)
    date_expedition = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Commande'

    def __str__(self):
        return f"{self.numero} — {self.client.nom_complet} — {self.get_statut_display()}"

    def save(self, *args, **kwargs):
        if not self.numero:
            from django.utils import timezone
            annee = timezone.now().year
            last = Commande.objects.filter(
                numero__startswith=f"CMD-{annee}-"
            ).order_by('-date_creation').first()
            if last:
                try:
                    num = int(last.numero.split('-')[-1]) + 1
                except (IndexError, ValueError):
                    num = 1
            else:
                num = 1
            self.numero = f"CMD-{annee}-{num:05d}"
        super().save(*args, **kwargs)

    def calculer_totaux(self):
        """Recalcule tous les montants de la commande"""
        self.sous_total = sum(
            ligne.prix_total for ligne in self.lignes.all()
        )
        # Frais de livraison selon la région
        tarifs = settings.AGROSHOP['LIVRAISON']
        region = (self.region_livraison or '').upper()
        self.frais_livraison = tarifs.get(region, tarifs.get('BAMAKO_VILLE', 2000))

        if self.mode_retrait == self.ModeRetrait.RETRAIT:
            self.frais_livraison = 0

        self.montant_total = (
            self.sous_total
            + self.frais_livraison
            - self.reduction_points
            - self.reduction_promo
        )
        self.save()

    def confirmer(self):
        """Confirme la commande — vérifie le stock pour chaque ligne"""
        from django.utils import timezone
        from agroshop.apps.produits.models import Produit

        if self.statut != self.Statut.PANIER:
            raise ValueError("Seul un panier peut être confirmé")

        # Vérification atomique du stock pour toutes les lignes
        ligne_ids = [ligne.produit_id for ligne in self.lignes.all()]
        produits_verrouilles = {
            produit.id: produit
            for produit in Produit.objects.select_for_update().filter(pk__in=ligne_ids)
        }

        for ligne in self.lignes.all():
            produit = produits_verrouilles.get(ligne.produit_id)
            if not produit:
                raise ValueError(f"Produit introuvable pour la ligne {ligne.id}")
            produit.verifier_stock(ligne.quantite)

        # Réservation du stock
        for ligne in self.lignes.all():
            produit = produits_verrouilles.get(ligne.produit_id)
            produit.stock_reserve += ligne.quantite
            produit.save()

        self.statut = self.Statut.CONFIRMEE
        self.date_confirmation = timezone.now()
        self.save()

    def marquer_payee(self, transaction_id, commission_plateforme=0):
        """Appelé par le webhook de paiement après confirmation (ESCROW).
        
        Étapes :
        1. Paiement client CONFIRMÉ
        2. Stock DÉDUIT et mouvements enregistrés
        3. Points de fidélité attribués
        4. Payout initié AVEC commission séparée
        5. Commande reste en PAYEE jusqu'à payout TRANSFERÉ
        
        Note: L'ordre ne passe à PREPARATION que si payout confirmé.
        """
        from django.utils import timezone
        from agroshop.apps.produits.models import MouvementStock

        if self.statut != self.Statut.CONFIRMEE:
            raise ValueError("La commande doit être confirmée avant d'être payée")

        # Déduction définitive du stock + création des mouvements
        for ligne in self.lignes.all():
            produit = ligne.produit
            stock_avant = produit.quantite_stock

            produit.quantite_stock -= ligne.quantite
            produit.stock_reserve -= ligne.quantite
            produit.save()

            MouvementStock.objects.create(
                produit=produit,
                type=MouvementStock.TypeMouvement.SORTIE_VENTE,
                quantite=-ligne.quantite,
                stock_avant=stock_avant,
                stock_apres=produit.quantite_stock,
                motif=f"Vente commande {self.numero}",
                commande=self
            )

            # Alerte si stock sous le seuil
            if produit.quantite_stock <= produit.seuil_alerte:
                from agroshop.apps.notifications.service import envoyer_alerte_stock
                envoyer_alerte_stock(produit)

        # Attribution des points de fidélité
        points_gagnes = self.client.ajouter_points(
            float(self.montant_total), raison=f"Commande {self.numero}"
        )
        self.points_gagnes = points_gagnes

        # Mise à jour du client
        self.client.dernier_achat = timezone.now()
        self.client.save()
        self.client.mettre_a_jour_statut()

        self.statut = self.Statut.PAYEE
        self.date_paiement = timezone.now()
        self.save()

        # Notification SMS de confirmation
        from agroshop.apps.notifications.service import envoyer_confirmation_commande, envoyer_upsell_email
        envoyer_confirmation_commande(self)
        envoyer_upsell_email(self)

        # Création de l'enregistrement de payout ESCROW vers le vendeur
        try:
            from agroshop.apps.paiements.service import PaiementService
            PaiementService.initier_payout(self, frais_commission=commission_plateforme)
        except Exception as e:
            logger = __import__('logging').getLogger(__name__)
            logger.error(f"Impossible d'initier le payout pour commande {self.numero}: {e}")
    
    def peut_avancer_preparation(self):
        """Vérifie si la commande peut passer en PREPARATION.
        
        Condition: Paiement confirmé ET Payout transféré (escrow complet).
        """
        if self.statut != self.Statut.PAYEE:
            return False, "La commande doit être payée"
        
        payouts = self.payouts.all()
        if not payouts.exists():
            return False, "Aucun payout créé pour cette commande"
        
        # Tous les payouts doivent être transferes
        if payouts.filter(statut__in=['initie', 'a_transferer', 'echoue', 'annule']).exists():
            return False, "Tous les payouts doivent être transférés"
        
        return True, "Escrow complet — commande prête pour la préparation"
    
    def avancer_preparation(self):
        """Marque la commande comme prête pour la préparation.
        Appelé UNIQUEMENT si escrow est confirmé (payout TRANSFERÉ).
        """
        from django.utils import timezone
        
        peut_avancer, raison = self.peut_avancer_preparation()
        if not peut_avancer:
            raise ValueError(raison)
        
        self.statut = self.Statut.PREPARATION
        self.save()
        
        logger = __import__('logging').getLogger(__name__)
        logger.info(f"Commande {self.numero} avancée en PREPARATION (payout confirmé)")


class LigneCommande(models.Model):
    """Ligne de produit dans une commande"""
    commande = models.ForeignKey(Commande, on_delete=models.CASCADE, related_name='lignes')
    produit = models.ForeignKey('produits.Produit', on_delete=models.PROTECT)
    quantite = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=0,
                                         help_text="Prix au moment de la commande (ne pas modifier)")
    prix_total = models.DecimalField(max_digits=12, decimal_places=0)
    notes = models.CharField(max_length=200, blank=True)

    class Meta:
        unique_together = ['commande', 'produit']

    def save(self, *args, **kwargs):
        # Capturer le prix au moment de la commande
        if not self.prix_unitaire:
            self.prix_unitaire = self.produit.prix_unitaire
        self.prix_total = self.prix_unitaire * self.quantite
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.commande.numero} | {self.produit.nom} × {self.quantite}"


class CodePromo(models.Model):
    """Codes promotionnels"""
    code = models.CharField(max_length=20, unique=True)
    description = models.CharField(max_length=200)
    type_reduction = models.CharField(
        max_length=12,
        choices=[('pourcentage', 'Pourcentage'), ('montant', 'Montant fixe')],
        default='pourcentage'
    )
    valeur = models.DecimalField(max_digits=8, decimal_places=2,
                                  help_text="% ou montant FCFA")
    montant_min_commande = models.DecimalField(max_digits=10, decimal_places=0, default=0)
    utilisations_max = models.IntegerField(null=True, blank=True)
    utilisations_actuelles = models.IntegerField(default=0)
    date_debut = models.DateTimeField()
    date_fin = models.DateTimeField()
    actif = models.BooleanField(default=True)

    def __str__(self):
        return f"{self.code} — {self.description}"

    def calculer_reduction(self, montant):
        if self.type_reduction == 'pourcentage':
            return montant * self.valeur / 100
        return min(self.valeur, montant)
