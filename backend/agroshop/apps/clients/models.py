"""
AGROSHOP MALI — Modèles Clients
CRM agricole, programme de fidélité, parrainage
"""
from django.conf import settings
from django.db import models
from django.core.validators import RegexValidator
import uuid


class Vendeur(models.Model):
    """Profil vendeur / boutique pour marketplace et paiements au vendeur"""

    class Statut(models.TextChoices):
        NOUVEAU = 'nouveau', 'Nouveau'
        ACTIF = 'actif', 'Actif'
        SUSPENDU = 'suspendu', 'Suspendu'
        BLOQUE = 'bloque', 'Bloqué'

    class ModePaiementPreference(models.TextChoices):
        ORANGE_MONEY = 'orange_money', 'Orange Money'
        MOOV_MONEY = 'moov_money', 'Moov Money (Flooz)'
        WAVE = 'wave', 'Wave'
        IBAN = 'iban', 'Virement bancaire'
        ESPECES = 'especes', 'Espèces'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='vendor_profile'
    )
    code_vendeur = models.CharField(max_length=10, unique=True, help_text="Ex: VEN-00012")
    nom_boutique = models.CharField(max_length=200)
    telephone = models.CharField(
        max_length=15, unique=True,
        validators=[RegexValidator(r'^\+?223[0-9]{8}$', 'Numéro malien invalide. Format: +22376XXXXXXX')],
        help_text="Ex: +22376000000"
    )
    telephone_secondaire = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)

    region = models.CharField(max_length=20, blank=True)
    ville = models.CharField(max_length=100, blank=True)
    adresse_complete = models.TextField(blank=True)

    mode_paiement_prefere = models.CharField(
        max_length=20,
        choices=ModePaiementPreference.choices,
        default=ModePaiementPreference.ORANGE_MONEY,
        help_text="Mode de paiement préféré pour les transferts de commissions"
    )
    compte_mobile = models.CharField(
        max_length=15, blank=True,
        help_text="Compte mobile du vendeur pour Orange/Wave/Moov"
    )
    iban = models.CharField(max_length=34, blank=True, help_text="IBAN ou numéro de compte bancaire")

    kyc_statut = models.CharField(
        max_length=20,
        choices=[('pending', 'En attente'), ('validated', 'Validé'), ('rejected', 'Rejeté')],
        default='pending'
    )
    kyc_date = models.DateTimeField(null=True, blank=True)
    kyc_notes = models.TextField(blank=True, help_text="Notes internes KYC")

    actif = models.BooleanField(default=True)
    date_inscription = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-date_inscription']
        verbose_name = 'Vendeur'

    def __str__(self):
        return f"{self.code_vendeur} — {self.nom_boutique}"

    def save(self, *args, **kwargs):
        if not self.code_vendeur:
            last = Vendeur.objects.order_by('-date_inscription').first()
            if last and last.code_vendeur:
                try:
                    num = int(last.code_vendeur.split('-')[1]) + 1
                except (IndexError, ValueError):
                    num = 1
            else:
                num = 1
            self.code_vendeur = f"VEN-{num:05d}"
        super().save(*args, **kwargs)


class Client(models.Model):
    """Profil agriculteur client de la boutique"""

    class Statut(models.TextChoices):
        NOUVEAU = 'nouveau', 'Nouveau'
        ACTIF = 'actif', 'Actif'
        VIP = 'vip', 'VIP'
        INACTIF = 'inactif', 'Inactif'

    class Region(models.TextChoices):
        BAMAKO = 'bamako', 'Bamako'
        SIKASSO = 'sikasso', 'Sikasso'
        SEGOU = 'segou', 'Ségou'
        MOPTI = 'mopti', 'Mopti'
        KAYES = 'kayes', 'Kayes'
        KOULIKORO = 'koulikoro', 'Koulikoro'
        GAO = 'gao', 'Gao'
        TOMBOUCTOU = 'tombouctou', 'Tombouctou'
        KIDAL = 'kidal', 'Kidal'
        MENAKA = 'menaka', 'Ménaka'
        TAOUDENIT = 'taoudenit', 'Taoudénit'

    class ModePaiementPreference(models.TextChoices):
        ORANGE_MONEY = 'orange_money', 'Orange Money'
        MOOV_MONEY = 'moov_money', 'Moov Money (Flooz)'
        WAVE = 'wave', 'Wave'
        ESPECES = 'especes', 'Espèces (retrait boutique)'

    # Identifiants
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, null=True, blank=True)
    code_client = models.CharField(max_length=10, unique=True, help_text="Ex: CLI-00145")

    # Informations personnelles
    nom_complet = models.CharField(max_length=200)
    telephone = models.CharField(
        max_length=15, unique=True,
        validators=[RegexValidator(r'^\+?223[0-9]{8}$', 'Numéro malien invalide. Format: +22376XXXXXXX')],
        help_text="Ex: +22376000000"
    )
    telephone_secondaire = models.CharField(max_length=15, blank=True)
    email = models.EmailField(blank=True)

    # Localisation
    region = models.CharField(max_length=20, choices=Region.choices, default=Region.BAMAKO)
    ville = models.CharField(max_length=100, blank=True)
    quartier = models.CharField(max_length=100, blank=True)
    adresse_complete = models.TextField(blank=True, help_text="Adresse de livraison principale")
    coordonnees_gps = models.CharField(max_length=50, blank=True, help_text="Lat,Lon pour la livraison")

    # Profil agricole — CRUCIAL pour les recommandations
    cultures_pratiquees = models.JSONField(
        default=list,
        help_text="Ex: ['mil', 'sorgho', 'niebe'] — cultures habituelles du client"
    )
    superficie_ha = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text="Surface agricole exploitée en hectares"
    )
    type_exploitation = models.CharField(
        max_length=100, blank=True,
        help_text="Ex: familiale, semi-commerciale, Office du Niger"
    )
    equipement_irrigation = models.BooleanField(
        default=False, help_text="Le client dispose-t-il d'irrigation ?"
    )
    zone_office_niger = models.BooleanField(
        default=False, help_text="Client dans la zone de l'Office du Niger (riz irrigué)"
    )
    cotonculteur = models.BooleanField(
        default=False, help_text="Client producteur de coton (CMDT)"
    )

    # Programme fidélité
    points_fidelite = models.IntegerField(default=0)
    statut = models.CharField(max_length=10, choices=Statut.choices, default=Statut.NOUVEAU)

    # Parrainage
    parraine_par = models.ForeignKey(
        'self', on_delete=models.SET_NULL, null=True, blank=True,
        related_name='parrainages', help_text="Client qui a recommandé ce client"
    )

    # Préférences
    mode_paiement_prefere = models.CharField(
        max_length=20, choices=ModePaiementPreference.choices,
        default=ModePaiementPreference.ORANGE_MONEY
    )
    accepte_sms = models.BooleanField(default=True, help_text="Accepte les SMS promotionnels")
    accepte_email = models.BooleanField(default=True, help_text="Accepte les e-mails marketing et transactionnels")
    langue_preferee = models.CharField(
        max_length=5, choices=[('fr', 'Français'), ('bm', 'Bambara')],
        default='fr'
    )

    # Métadonnées
    date_inscription = models.DateTimeField(auto_now_add=True)
    date_modification = models.DateTimeField(auto_now=True)
    dernier_achat = models.DateTimeField(null=True, blank=True)
    notes_vendeur = models.TextField(blank=True, help_text="Notes internes (non visible client)")

    class Meta:
        ordering = ['-date_inscription']
        verbose_name = 'Client'

    def __str__(self):
        return f"{self.code_client} — {self.nom_complet} ({self.telephone})"

    def save(self, *args, **kwargs):
        if not self.code_client:
            # Génération automatique du code client
            last = Client.objects.order_by('-date_inscription').first()
            if last and last.code_client:
                try:
                    num = int(last.code_client.split('-')[1]) + 1
                except (IndexError, ValueError):
                    num = 1
            else:
                num = 1
            self.code_client = f"CLI-{num:05d}"
        super().save(*args, **kwargs)

    def _get_tiers(self):
        from django.conf import settings
        return settings.AGROSHOP['FIDELITE']['TIERS']

    @property
    def loyalty_tier(self):
        tiers = sorted(self._get_tiers(), key=lambda t: t['seuil'])
        current = tiers[0]
        for tier in tiers:
            if self.points_fidelite >= tier['seuil']:
                current = tier
        return current

    @property
    def loyalty_badge(self):
        return self.loyalty_tier['nom']

    @property
    def loyalty_benefits(self):
        return self.loyalty_tier.get('benefices', [])

    @property
    def points_valeur(self):
        from django.conf import settings
        return self.points_fidelite * settings.AGROSHOP['FIDELITE']['VALEUR_POINT']

    @property
    def points_avant_prochain_tier(self):
        tiers = sorted(self._get_tiers(), key=lambda t: t['seuil'])
        for tier in tiers:
            if tier['seuil'] > self.points_fidelite:
                return tier['seuil'] - self.points_fidelite
        return 0

    def _build_point_pool(self):
        pool = []
        for transaction in self.transactions_fidelite.order_by('date'):
            if transaction.points > 0:
                pool.append({'transaction': transaction, 'available': transaction.points})
            elif transaction.points < 0:
                remaining = -transaction.points
                for entry in pool:
                    if remaining <= 0:
                        break
                    if entry['available'] <= 0:
                        continue
                    use = min(entry['available'], remaining)
                    entry['available'] -= use
                    remaining -= use
        return pool

    def expirer_points(self):
        """Expire les points anciens selon la règle de fidélité."""
        from django.utils import timezone
        from django.conf import settings

        now = timezone.now()
        cfg = settings.AGROSHOP['FIDELITE']
        pool = self._build_point_pool()
        expirable = 0
        for entry in pool:
            tx = entry['transaction']
            if tx.date_expiration and tx.date_expiration <= now and entry['available'] > 0:
                expirable += entry['available']

        if expirable <= 0:
            return 0

        points_to_expire = min(expirable, self.points_fidelite)
        self.points_fidelite = max(0, self.points_fidelite - points_to_expire)
        self.save()
        TransactionFidelite.objects.create(
            client=self,
            type=TransactionFidelite.Type.EXPIRATION,
            points=-points_to_expire,
            solde_apres=self.points_fidelite,
            raison='Expiration de points fidélité'
        )
        return points_to_expire

    def mettre_a_jour_statut(self):
        """Met à jour automatiquement le statut VIP/Actif/Nouveau"""
        from django.utils import timezone
        from datetime import timedelta

        total_achats = self.commandes.filter(
            statut__in=['livre', 'confirme']
        ).aggregate(
            total=models.Sum('montant_total')
        )['total'] or 0

        if total_achats >= 500_000:  # 500 000 FCFA → VIP
            self.statut = self.Statut.VIP
        elif total_achats > 0:
            self.statut = self.Statut.ACTIF

        # Inactif si pas d'achat depuis 12 mois
        if self.dernier_achat and self.dernier_achat < timezone.now() - timedelta(days=365):
            if self.statut != self.Statut.VIP:
                self.statut = self.Statut.INACTIF

        self.save()

    def ajouter_points(self, montant_fcfa, raison='achat'):
        """Ajoute des points de fidélité selon le montant dépensé"""
        from django.conf import settings
        from django.utils import timezone
        from datetime import timedelta

        cfg = settings.AGROSHOP['FIDELITE']
        points = int(montant_fcfa // 1000) * cfg['POINTS_PAR_1000']

        # Double points en avril-mai (pré-hivernage)
        mois_actuel = timezone.now().strftime('%m')
        if mois_actuel in cfg['DOUBLE_POINTS_SAISON']:
            points *= 2

        if points > 0:
            self.points_fidelite += points
            self.save()
            expiration = timezone.now() + timedelta(days=cfg['DAYS_EXPIRATION_POINTS'])
            TransactionFidelite.objects.create(
                client=self,
                type=TransactionFidelite.Type.GAIN,
                points=points,
                solde_apres=self.points_fidelite,
                raison=f"{raison} — {int(montant_fcfa):,} FCFA",
                date_expiration=expiration
            )
        return points

    def utiliser_points(self, points_a_utiliser):
        """Utilise des points pour une réduction"""
        from django.conf import settings
        cfg = settings.AGROSHOP['FIDELITE']

        if points_a_utiliser < cfg['MIN_POINTS_UTILISE']:
            raise ValueError(f"Minimum {cfg['MIN_POINTS_UTILISE']} points requis")
        if points_a_utiliser > self.points_fidelite:
            raise ValueError("Points insuffisants")

        reduction = points_a_utiliser * cfg['VALEUR_POINT']
        self.points_fidelite -= points_a_utiliser
        self.save()

        TransactionFidelite.objects.create(
            client=self,
            type=TransactionFidelite.Type.UTILISATION,
            points=-points_a_utiliser,
            solde_apres=self.points_fidelite,
            raison=f"Réduction de {reduction:,} FCFA utilisée"
        )
        return reduction


class TransactionFidelite(models.Model):
    """Historique complet des points de fidélité"""

    class Type(models.TextChoices):
        GAIN = 'gain', 'Gain de points'
        UTILISATION = 'utilisation', 'Utilisation de points'
        BONUS = 'bonus', 'Bonus (parrainage, promo)'
        EXPIRATION = 'expiration', 'Expiration'
        AJUSTEMENT = 'ajustement', 'Ajustement manuel'

    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='transactions_fidelite')
    type = models.CharField(max_length=20, choices=Type.choices)
    points = models.IntegerField(help_text="Positif = gain, négatif = utilisation")
    solde_apres = models.IntegerField()
    raison = models.CharField(max_length=300)
    commande = models.ForeignKey(
        'commandes.Commande', on_delete=models.SET_NULL, null=True, blank=True
    )
    date = models.DateTimeField(auto_now_add=True)
    date_expiration = models.DateTimeField(null=True, blank=True, help_text='Date d’expiration des points pour les transactions positives')

    class Meta:
        ordering = ['-date']

    def __str__(self):
        signe = '+' if self.points > 0 else ''
        return f"{self.client.nom_complet} | {signe}{self.points} pts | {self.raison}"


class Adresse(models.Model):
    """Adresses de livraison sauvegardées par un client"""
    client = models.ForeignKey(Client, on_delete=models.CASCADE, related_name='adresses')
    libelle = models.CharField(max_length=50, help_text="Ex: Domicile, Champ, Bureau")
    region = models.CharField(max_length=20, choices=Client.Region.choices)
    ville = models.CharField(max_length=100)
    quartier = models.CharField(max_length=100, blank=True)
    details = models.TextField(help_text="Repères, description précise pour le livreur")
    coordonnees_gps = models.CharField(max_length=50, blank=True)
    principale = models.BooleanField(default=False)

    class Meta:
        ordering = ['-principale', 'libelle']

    def __str__(self):
        return f"{self.client.nom_complet} — {self.libelle} ({self.ville})"
