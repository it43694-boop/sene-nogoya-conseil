"""
AGROSHOP MALI — Modèles Produits
Catalogue, stock, mouvements, catégories
"""
from django.db import models
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils.text import slugify
from django.conf import settings
import uuid


class Categorie(models.Model):
    """Catégorie de produit agricole"""

    class Type(models.TextChoices):
        SEMENCES = 'semences', 'Semences'
        ENGRAIS = 'engrais', 'Engrais & Fertilisants'
        PHYTO = 'phyto', 'Produits Phytosanitaires'
        MATERIEL = 'materiel', 'Matériel Agricole'
        IRRIGATION = 'irrigation', 'Irrigation & Eau'
        ALIMENTATION = 'alimentation', 'Alimentation Animale'
        AUTRE = 'autre', 'Autre'

    nom = models.CharField(max_length=100)
    type = models.CharField(max_length=20, choices=Type.choices)
    description = models.TextField(blank=True)
    icone = models.CharField(max_length=10, default='🌱', help_text="Emoji représentant la catégorie")
    ordre = models.PositiveIntegerField(default=0, help_text="Ordre d'affichage")
    actif = models.BooleanField(default=True)

    class Meta:
        ordering = ['ordre', 'nom']
        verbose_name = 'Catégorie'

    def __str__(self):
        return self.nom


class Produit(models.Model):
    """Produit agricole du catalogue"""

    class Unite(models.TextChoices):
        KG = 'kg', 'Kilogramme (kg)'
        SAC_50KG = 'sac_50kg', 'Sac 50kg'
        SAC_25KG = 'sac_25kg', 'Sac 25kg'
        SAC_10KG = 'sac_10kg', 'Sac 10kg'
        SAC_5KG = 'sac_5kg', 'Sac 5kg'
        SACHET = 'sachet', 'Sachet'
        LITRE = 'litre', 'Litre'
        BIDON_5L = 'bidon_5l', 'Bidon 5L'
        BIDON_20L = 'bidon_20l', 'Bidon 20L'
        UNITE = 'unite', 'Unité'

    class Saison(models.TextChoices):
        HIVERNAGE = 'hivernage', 'Hivernage (juin–oct)'
        CONTRE_SAISON = 'contre_saison', 'Contre-saison (nov–mai)'
        TOUTE_SAISON = 'toute_saison', 'Toute saison'

    # Identifiants
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    reference = models.CharField(max_length=30, unique=True, help_text="Ex: SEM-MIL-001")

    # Infos générales
    nom = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    categorie = models.ForeignKey(Categorie, on_delete=models.PROTECT, related_name='produits')
    vendeur = models.ForeignKey(
        'clients.Vendeur', on_delete=models.SET_NULL,
        null=True, blank=True, related_name='produits',
        help_text="Vendeur / boutique propriétaire du produit"
    )
    description = models.TextField()
    description_courte = models.CharField(max_length=250)

    # Caractéristiques agricoles (spécifiques au contexte malien)
    variete = models.CharField(max_length=100, blank=True, help_text="Ex: Souna III, CE145")
    cycle_jours = models.PositiveIntegerField(null=True, blank=True, help_text="Durée du cycle cultural en jours")
    rendement_tonne_ha = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    saison = models.CharField(max_length=20, choices=Saison.choices, default=Saison.TOUTE_SAISON)
    cultures_cibles = models.CharField(max_length=300, blank=True, help_text="Ex: mil, sorgho, maïs")
    composition = models.CharField(max_length=200, blank=True, help_text="Ex: N46% pour l'urée")
    dose_ha = models.CharField(max_length=100, blank=True, help_text="Dose recommandée par hectare")
    precautions = models.TextField(blank=True, help_text="Précautions d'usage, stockage")
    origine = models.CharField(max_length=100, blank=True, help_text="Pays ou institution d'origine")
    certifie_cmdt = models.BooleanField(default=False, help_text="Certifié CMDT (pour le coton)")
    certifie_ica = models.BooleanField(default=False, help_text="Certifié IER/ICRISAT")

    # Prix et unités
    prix_unitaire = models.DecimalField(max_digits=10, decimal_places=0,
                                         validators=[MinValueValidator(1)],
                                         help_text="Prix en FCFA (XOF)")
    prix_gros = models.DecimalField(max_digits=10, decimal_places=0, null=True, blank=True,
                                     help_text="Prix en gros (si applicable)")
    quantite_min_gros = models.PositiveIntegerField(null=True, blank=True,
                                                     help_text="Qté minimum pour prix gros")
    unite = models.CharField(max_length=20, choices=Unite.choices, default=Unite.UNITE)
    tva = models.DecimalField(max_digits=4, decimal_places=2, default=0,
                               help_text="TVA en % (généralement 0% pour intrants agricoles au Mali)")

    # Stock
    quantite_stock = models.IntegerField(default=0, validators=[MinValueValidator(0)])
    seuil_alerte = models.IntegerField(default=10, help_text="Alerte SMS si stock passe sous ce seuil")
    stock_reserve = models.IntegerField(default=0, help_text="Quantité réservée (commandes en cours)")

    # Médias
    photo_principale = models.ImageField(upload_to='produits/photos/', null=True, blank=True)
    photo_2 = models.ImageField(upload_to='produits/photos/', null=True, blank=True)
    photo_3 = models.ImageField(upload_to='produits/photos/', null=True, blank=True)

    # Statut
    actif = models.BooleanField(default=True)
    en_vedette = models.BooleanField(default=False)
    nouveau = models.BooleanField(default=False)
    stock_limite = models.BooleanField(default=False)

    # Métadonnées
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-en_vedette', 'nom']
        verbose_name = 'Produit'

    def __str__(self):
        return f"{self.reference} — {self.nom}"

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.nom)
        super().save(*args, **kwargs)

    @property
    def stock_disponible(self):
        """Stock réellement disponible à la vente"""
        return max(0, self.quantite_stock - self.stock_reserve)

    @property
    def est_disponible(self):
        """Produit est disponible à la vente (actif et en stock)"""
        return self.actif and self.stock_disponible > 0

    @property
    def note_moyenne(self):
        return self.avis.filter(est_publie=True).aggregate(moyenne=models.Avg('note'))['moyenne'] or 0

    @property
    def avis_count(self):
        return self.avis.filter(est_publie=True).count()

    def verifier_stock(self, quantite_demandee):
        """Vérifie si la quantité demandée est disponible pour la vente."""
        if quantite_demandee > self.stock_disponible:
            raise ValueError(
                f"Stock insuffisant pour {self.nom}. "
                f"Disponible : {self.stock_disponible} {self.unite}. "
                f"Demandé : {quantite_demandee}."
            )
        return True


class ProduitAvis(models.Model):
    """Avis client réel attaché à un produit"""

    produit = models.ForeignKey(
        Produit,
        on_delete=models.CASCADE,
        related_name='avis',
    )
    client = models.ForeignKey(
        'clients.Client',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='avis_produits',
    )
    auteur_nom = models.CharField(max_length=120, blank=True)
    note = models.IntegerField(
        default=5,
        validators=[MinValueValidator(1), MaxValueValidator(5)],
        help_text='Note de 1 à 5 étoiles',
    )
    commentaire = models.TextField(blank=True)
    est_publie = models.BooleanField(default=True)
    date_creation = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date_creation']
        verbose_name = 'Avis produit'

    def __str__(self):
        return f"Avis {self.note}★ - {self.produit.nom}"
    @property
    def prix_affiche(self):
        """Prix en FCFA formaté"""
        # ProduitAvis n'a pas de champ prix_unitaire — retourner chaîne vide si absent
        return getattr(self, 'prix_unitaire', 0) and f"{int(getattr(self, 'prix_unitaire', 0)):,} FCFA".replace(',', ' ') or ''


class MouvementStock(models.Model):
    """
    Trace tous les mouvements de stock.
    Indispensable pour l'audit et la comptabilité.
    """

    class TypeMouvement(models.TextChoices):
        ENTREE = 'entree', 'Entrée (réapprovisionnement)'
        SORTIE_VENTE = 'sortie_vente', 'Sortie (vente)'
        SORTIE_PERTE = 'sortie_perte', 'Sortie (perte/avarie)'
        SORTIE_DON = 'sortie_don', 'Sortie (don/échantillon)'
        AJUSTEMENT = 'ajustement', 'Ajustement inventaire'

    produit = models.ForeignKey(Produit, on_delete=models.CASCADE, related_name='mouvements')
    type = models.CharField(max_length=20, choices=TypeMouvement.choices)
    quantite = models.IntegerField(help_text="Positif pour entrée, négatif pour sortie")
    stock_avant = models.IntegerField()
    stock_apres = models.IntegerField()
    motif = models.CharField(max_length=300, blank=True)
    commande = models.ForeignKey(
        'commandes.Commande', on_delete=models.SET_NULL, null=True, blank=True
    )
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True
    )
    date = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-date']
        verbose_name = 'Mouvement de stock'

    def __str__(self):
        signe = '+' if self.quantite > 0 else ''
        return f"{self.produit.nom} | {signe}{self.quantite} | {self.get_type_display()}"


class Offre(models.Model):
    """Offre du jour — offres personnalisées créées par l'admin"""

    produit = models.ForeignKey(
        Produit, on_delete=models.CASCADE, related_name='offres'
    )
    
    # Réduction : soit en pourcentage, soit montant fixe
    reduction_pourcentage = models.DecimalField(
        max_digits=5, decimal_places=2, default=0, validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="Réduction en pourcentage (ex: 10 pour 10%)"
    )
    reduction_montant = models.DecimalField(
        max_digits=10, decimal_places=0, default=0, validators=[MinValueValidator(0)],
        help_text="Réduction en montant fixe FCFA (optionnel — utilisé si > 0)"
    )
    
    # Dates
    date_debut = models.DateTimeField(help_text="Quand l'offre commence")
    date_fin = models.DateTimeField(help_text="Quand l'offre se termine")
    
    # Statut
    actif = models.BooleanField(default=True)
    
    # Métadonnées
    titre = models.CharField(max_length=200, default="Offre du jour", help_text="Titre affiché au client")
    description = models.TextField(blank=True, help_text="Description optionnelle de l'offre")
    
    date_creation = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    cree_par = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='offres_creees'
    )

    class Meta:
        ordering = ['-date_debut']
        verbose_name = 'Offre'

    def __str__(self):
        return f"Offre: {self.produit.nom} (-{self.reduction_pourcentage}% ou -{self.reduction_montant}FCFA) jusqu'au {self.date_fin.strftime('%d/%m/%Y')}"

    @property
    def est_active(self):
        """Vérifie si l'offre est actuellement valide (dates et statut)"""
        from django.utils import timezone
        now = timezone.now()
        return self.actif and self.date_debut <= now <= self.date_fin

    def prix_avec_reduction(self):
        """Calcule le prix final après réduction"""
        prix = float(self.produit.prix_unitaire)
        if self.reduction_montant > 0:
            return max(0, prix - float(self.reduction_montant))
        if self.reduction_pourcentage > 0:
            return prix * (1 - float(self.reduction_pourcentage) / 100)
        return prix
