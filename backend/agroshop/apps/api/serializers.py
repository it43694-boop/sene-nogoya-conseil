"""
AGROSHOP MALI — Serializers DRF
Conversion modèles ↔ JSON pour toutes les API
"""
from django.contrib.auth import get_user_model
from django.core.exceptions import ObjectDoesNotExist
from rest_framework import serializers
from agroshop.apps.produits.image_defaults import get_default_product_image_url
from agroshop.apps.produits.models import Produit, Categorie, MouvementStock, ProduitAvis, Offre
from agroshop.apps.clients.models import Client, Adresse, TransactionFidelite
from agroshop.apps.commandes.models import Commande, LigneCommande, CodePromo
from agroshop.apps.paiements.models import Paiement, Payout


def get_vendor_profile(obj):
    try:
        return obj.vendor_profile
    except (ObjectDoesNotExist, AttributeError):
        return None


# Helper for image validation
def _validate_image_file(file_obj, max_bytes=3 * 1024 * 1024, max_width=4000, max_height=4000):
    """Valide la taille et dimensions d'une image si possible.
    Ne lève une ValidationError que si la taille dépasse la limite ou dimensions invalides.
    Si Pillow n'est pas installé, on vérifie seulement la taille."""
    if file_obj is None:
        return True
    # Taille en octets
    try:
        size = getattr(file_obj, 'size', None)
        if size is not None and int(size) > max_bytes:
            raise serializers.ValidationError(f"Image trop volumineuse (max {max_bytes // (1024*1024)}MB)")
    except Exception:
        # Ne pas bloquer si attribut size inaccessible
        pass

    # Vérifier dimensions si Pillow disponible
    try:
        from PIL import Image
        # Certains file_obj sont InMemoryUploadedFile; rewind pour lecture
        file_obj.seek(0)
        img = Image.open(file_obj)
        width, height = img.size
        if width > max_width or height > max_height:
            raise serializers.ValidationError(f"Dimensions image trop grandes (max {max_width}×{max_height})")
        file_obj.seek(0)
    except ImportError:
        # Pillow non disponible — on ne vérifie que la taille
        pass
    except serializers.ValidationError:
        raise
    except Exception:
        # Toute autre erreur d'ouverture d'image est ignorée (validation non bloquante)
        pass
    return True


# ============================================================
# PRODUITS
# ============================================================

class CategorieSerializer(serializers.ModelSerializer):
    nb_produits = serializers.SerializerMethodField()

    class Meta:
        model = Categorie
        fields = ['id', 'nom', 'type', 'description', 'icone', 'nb_produits']

    def get_nb_produits(self, obj):
        return obj.produits.filter(actif=True).count()


class ProduitListSerializer(serializers.ModelSerializer):
    """Serializer léger pour la liste catalogue (performances)"""
    categorie_nom = serializers.CharField(source='categorie.nom', read_only=True)
    categorie_icone = serializers.CharField(source='categorie.icone', read_only=True)
    vendeur_id = serializers.SerializerMethodField()
    vendeur_nom = serializers.SerializerMethodField()
    stock_disponible = serializers.IntegerField(read_only=True)
    est_disponible = serializers.BooleanField(read_only=True)
    prix_affiche = serializers.CharField(read_only=True)
    photo_principale = serializers.SerializerMethodField()
    photo_2 = serializers.SerializerMethodField()
    photo_3 = serializers.SerializerMethodField()

    def get_vendeur_id(self, obj):
        return obj.vendeur.id if obj.vendeur else None

    def get_vendeur_nom(self, obj):
        return obj.vendeur.nom_boutique if obj.vendeur else None

    def get_photo_principale(self, obj):
        if obj.photo_principale and hasattr(obj.photo_principale, 'url'):
            try:
                return obj.photo_principale.url
            except Exception:
                pass
        return get_default_product_image_url(obj.reference)

    def get_photo_2(self, obj):
        if obj.photo_2 and hasattr(obj.photo_2, 'url'):
            try:
                return obj.photo_2.url
            except Exception:
                pass
        return None

    def get_photo_3(self, obj):
        if obj.photo_3 and hasattr(obj.photo_3, 'url'):
            try:
                return obj.photo_3.url
            except Exception:
                pass
        return None

    class Meta:
        model = Produit
        fields = [
            'id', 'reference', 'nom', 'slug', 'description_courte',
            'categorie_nom', 'categorie_icone',
            'vendeur_id', 'vendeur_nom',
            'prix_unitaire', 'prix_affiche', 'unite',
            'stock_disponible', 'est_disponible',
            'photo_principale', 'photo_2', 'photo_3', 'en_vedette', 'nouveau', 'stock_limite',
            'saison', 'variete',
        ]


class ProduitAvisSerializer(serializers.ModelSerializer):
    client_nom = serializers.SerializerMethodField()

    class Meta:
        model = ProduitAvis
        fields = ['id', 'auteur_nom', 'client_nom', 'note', 'commentaire', 'date_creation']

    def get_client_nom(self, obj):
        if obj.client:
            return obj.client.nom_complet
        return obj.auteur_nom or 'Client anonyme'


class ProduitDetailSerializer(serializers.ModelSerializer):
    """Serializer complet pour la fiche produit"""
    categorie = CategorieSerializer(read_only=True)
    vendeur_id = serializers.SerializerMethodField()
    vendeur_nom = serializers.SerializerMethodField()
    stock_disponible = serializers.IntegerField(read_only=True)
    est_disponible = serializers.BooleanField(read_only=True)
    note_moyenne = serializers.FloatField(read_only=True)
    avis_count = serializers.IntegerField(read_only=True)
    avis_recents = serializers.SerializerMethodField()
    photo_principale = serializers.SerializerMethodField()

    def get_vendeur_id(self, obj):
        return obj.vendeur.id if obj.vendeur else None

    def get_vendeur_nom(self, obj):
        return obj.vendeur.nom_boutique if obj.vendeur else None

    def get_avis_recents(self, obj):
        avis = obj.avis.filter(est_publie=True)[:6]
        return ProduitAvisSerializer(avis, many=True).data

    def get_photo_principale(self, obj):
        if obj.photo_principale and hasattr(obj.photo_principale, 'url'):
            try:
                return obj.photo_principale.url
            except Exception:
                pass
        return get_default_product_image_url(obj.reference)

    # Validations fortes pour les champs modifiables côté admin
    def validate_prix_unitaire(self, value):
        if value is None:
            return value
        try:
            prix = float(value)
        except Exception:
            raise serializers.ValidationError("Le prix unitaire doit être un nombre valide.")
        if prix < 0:
            raise serializers.ValidationError("Le prix unitaire doit être supérieur ou égal à 0.")
        return prix

    def validate_quantite_stock(self, value):
        if value is None:
            return value
        try:
            q = int(value)
        except Exception:
            raise serializers.ValidationError("La quantité en stock doit être un entier.")
        if q < 0:
            raise serializers.ValidationError("La quantité en stock ne peut pas être négative.")
        return q

    def validate_seuil_alerte(self, value):
        if value is None:
            return value
        try:
            s = int(value)
        except Exception:
            raise serializers.ValidationError("Le seuil d'alerte doit être un entier.")
        if s < 0:
            raise serializers.ValidationError("Le seuil d'alerte ne peut pas être négatif.")
        return s

    def validate_photo_principale(self, file_obj):
        return _validate_image_file(file_obj)

    def validate_photo_2(self, file_obj):
        return _validate_image_file(file_obj)

    def validate_photo_3(self, file_obj):
        return _validate_image_file(file_obj)

    def validate(self, attrs):
        # vérifications groupées
        if 'prix_unitaire' in attrs and attrs.get('prix_unitaire') is not None and float(attrs['prix_unitaire']) < 0:
            raise serializers.ValidationError({'prix_unitaire': "Le prix unitaire doit être >= 0"})
        if 'quantite_stock' in attrs and attrs.get('quantite_stock') is not None and int(attrs['quantite_stock']) < 0:
            raise serializers.ValidationError({'quantite_stock': "La quantité en stock ne peut pas être négative"})
        return attrs

    class Meta:
        model = Produit
        fields = '__all__'
        # Restreindre les champs sensibles pour éviter modifications directes sans règles métier
        read_only_fields = [
            'id', 'reference', 'vendeur_id', 'vendeur_nom',
            'stock_reserve', 'date_creation', 'date_modification'
        ]


class MouvementStockSerializer(serializers.ModelSerializer):
    produit_nom = serializers.CharField(source='produit.nom', read_only=True)
    type_display = serializers.CharField(source='get_type_display', read_only=True)

    class Meta:
        model = MouvementStock
        fields = ['id', 'produit_nom', 'type', 'type_display', 'quantite',
                  'stock_avant', 'stock_apres', 'motif', 'date']


class OffreSerializer(serializers.ModelSerializer):
    """Serializer pour les offres du jour"""
    produit_nom = serializers.CharField(source='produit.nom', read_only=True)
    produit_reference = serializers.CharField(source='produit.reference', read_only=True)
    produit_prix = serializers.DecimalField(source='produit.prix_unitaire', max_digits=10, decimal_places=0, read_only=True)
    prix_reduit = serializers.SerializerMethodField()
    est_active = serializers.BooleanField(read_only=True)
    photo_principale = serializers.SerializerMethodField()

    def get_prix_reduit(self, obj):
        return int(obj.prix_avec_reduction())

    def get_photo_principale(self, obj):
        if obj.produit.photo_principale and hasattr(obj.produit.photo_principale, 'url'):
            try:
                return obj.produit.photo_principale.url
            except Exception:
                pass
        return get_default_product_image_url(obj.produit.reference)

    class Meta:
        model = Offre
        fields = [
            'id', 'produit', 'produit_nom', 'produit_reference',
            'produit_prix', 'prix_reduit', 'reduction_pourcentage', 'reduction_montant',
            'titre', 'description',
            'date_debut', 'date_fin', 'est_active',
            'photo_principale',
        ]
        read_only_fields = ['est_active', 'photo_principale']


# ============================================================
# CLIENTS
# ============================================================

class AdresseSerializer(serializers.ModelSerializer):
    class Meta:
        model = Adresse
        fields = '__all__'
        read_only_fields = ['client']


class ClientSerializer(serializers.ModelSerializer):
    adresses = AdresseSerializer(many=True, read_only=True)
    nb_commandes = serializers.SerializerMethodField()
    total_achats = serializers.SerializerMethodField()
    user_id = serializers.IntegerField(source='user.id', read_only=True)

    loyalty_badge = serializers.SerializerMethodField()
    loyalty_benefits = serializers.SerializerMethodField()
    points_valeur = serializers.SerializerMethodField()
    points_avant_prochain_tier = serializers.SerializerMethodField()

    class Meta:
        model = Client
        fields = [
            'id', 'code_client', 'nom_complet', 'telephone', 'telephone_secondaire',
            'email', 'region', 'ville', 'quartier', 'adresse_complete',
            'user_id',
            'cultures_pratiquees', 'superficie_ha', 'type_exploitation',
            'equipement_irrigation', 'zone_office_niger', 'cotonculteur',
            'points_fidelite', 'points_valeur', 'loyalty_badge',
            'loyalty_benefits', 'points_avant_prochain_tier', 'statut',
            'mode_paiement_prefere', 'accepte_sms', 'accepte_email', 'langue_preferee',
            'date_inscription', 'dernier_achat',
            'adresses', 'nb_commandes', 'total_achats',
        ]
        read_only_fields = ['code_client', 'points_fidelite', 'points_valeur',
                            'loyalty_badge', 'loyalty_benefits',
                            'points_avant_prochain_tier', 'statut', 'date_inscription']

    def get_loyalty_badge(self, obj):
        return obj.loyalty_badge

    def get_loyalty_benefits(self, obj):
        return obj.loyalty_benefits

    def get_points_valeur(self, obj):
        return int(obj.points_valeur)

    def get_points_avant_prochain_tier(self, obj):
        return int(obj.points_avant_prochain_tier)

    def get_nb_commandes(self, obj):
        return obj.commandes.filter(statut__in=['livree', 'payee', 'preparation', 'expedition']).count()

    def get_total_achats(self, obj):
        from django.db.models import Sum
        total = obj.commandes.filter(
            statut__in=['livree', 'payee', 'preparation', 'expedition']
        ).aggregate(total=Sum('montant_total'))['total']
        return int(total or 0)


class UserSerializer(serializers.ModelSerializer):
    role = serializers.SerializerMethodField()
    nom_complet = serializers.SerializerMethodField()

    class Meta:
        model = get_user_model()
        fields = [
            'id', 'username', 'email', 'is_active',
            'role', 'nom_complet', 'last_login', 'date_joined'
        ]

    def get_role(self, obj):
        if obj.is_superuser:
            return 'admin'
        if get_vendor_profile(obj) is not None:
            return 'vendeur'
        if obj.is_staff:
            return 'admin'
        if getattr(obj, 'client', None) is not None:
            return 'client'
        return 'utilisateur'

    def get_nom_complet(self, obj):
        vendor = get_vendor_profile(obj)
        if vendor is not None:
            return vendor.nom_boutique
        client = getattr(obj, 'client', None)
        return client.nom_complet if client else obj.username


class TransactionFideliteSerializer(serializers.ModelSerializer):
    class Meta:
        model = TransactionFidelite
        fields = ['id', 'type', 'points', 'solde_apres', 'raison', 'date']


# ============================================================
# COMMANDES
# ============================================================

class LigneCommandeSerializer(serializers.ModelSerializer):
    produit_nom = serializers.CharField(source='produit.nom', read_only=True)
    produit_photo = serializers.ImageField(source='produit.photo_principale', read_only=True)
    produit_unite = serializers.CharField(source='produit.unite', read_only=True)
    produit_reference = serializers.CharField(source='produit.reference', read_only=True)

    class Meta:
        model = LigneCommande
        fields = [
            'id', 'produit', 'produit_nom', 'produit_photo',
            'produit_unite', 'produit_reference',
            'quantite', 'prix_unitaire', 'prix_total', 'notes'
        ]
        read_only_fields = ['prix_unitaire', 'prix_total']


class CommandeSerializer(serializers.ModelSerializer):
    lignes = LigneCommandeSerializer(many=True, read_only=True)
    client_nom = serializers.CharField(source='client.nom_complet', read_only=True)
    client_telephone = serializers.CharField(source='client.telephone', read_only=True)
    statut_display = serializers.CharField(source='get_statut_display', read_only=True)
    estimated_delivery = serializers.SerializerMethodField()

    class Meta:
        model = Commande
        fields = [
            'id', 'numero', 'client', 'client_nom', 'client_telephone',
            'statut', 'statut_display',
            'sous_total', 'frais_livraison', 'reduction_points',
            'reduction_promo', 'montant_total',
            'points_utilises', 'points_gagnes',
            'mode_retrait', 'region_livraison', 'instructions_livraison',
            'date_livraison_souhaitee', 'date_livraison_effective',
            'notes_client',
            'date_creation', 'date_confirmation', 'date_paiement',
            'lignes',
            'estimated_delivery',
        ]
        read_only_fields = [
            'numero', 'sous_total', 'montant_total',
            'points_gagnes', 'date_creation',
            'date_confirmation', 'date_paiement',
        ]

    def get_estimated_delivery(self, obj):
        if obj.mode_retrait == Commande.ModeRetrait.RETRAIT:
            return 'Retrait en boutique sous 24h'
        if obj.mode_retrait == Commande.ModeRetrait.POINT_RELAIS:
            return 'Retrait en point relais sous 24h'
        if obj.date_livraison_souhaitee:
            return f"Livraison souhaitée le {obj.date_livraison_souhaitee.strftime('%d/%m/%Y')}"
        return 'Livraison estimée sous 2-3 jours'


class CreerCommandeSerializer(serializers.Serializer):
    """Serializer pour créer une commande depuis le panier"""
    lignes = serializers.ListField(child=serializers.DictField(), min_length=1)
    mode_retrait = serializers.ChoiceField(choices=Commande.ModeRetrait.choices,
                                            default=Commande.ModeRetrait.LIVRAISON)
    adresse_id = serializers.IntegerField(required=False, allow_null=True)
    region_livraison = serializers.CharField(required=False, allow_blank=True)
    instructions_livraison = serializers.CharField(required=False, allow_blank=True)
    date_livraison_souhaitee = serializers.DateField(required=False, allow_null=True)
    points_a_utiliser = serializers.IntegerField(default=0, min_value=0)
    code_promo = serializers.CharField(required=False, allow_blank=True)
    notes_client = serializers.CharField(required=False, allow_blank=True)

    def validate_lignes(self, lignes):
        from agroshop.apps.produits.models import Produit
        validated = []
        for ligne in lignes:
            produit_id = ligne.get('produit_id')
            quantite = ligne.get('quantite', 1)

            if not produit_id:
                raise serializers.ValidationError("produit_id est requis pour chaque ligne")
            if not isinstance(quantite, int) or quantite < 1:
                raise serializers.ValidationError(f"Quantité invalide pour produit {produit_id}")

            try:
                produit = Produit.objects.get(id=produit_id, actif=True)
            except Produit.DoesNotExist:
                raise serializers.ValidationError(f"Produit {produit_id} introuvable ou inactif")

            if produit.stock_disponible < quantite:
                raise serializers.ValidationError(
                    f"Stock insuffisant pour {produit.nom}. "
                    f"Disponible : {produit.stock_disponible}. Demandé : {quantite}."
                )
            validated.append({'produit': produit, 'quantite': quantite,
                               'notes': ligne.get('notes', '')})
        return validated


# ============================================================
# PAIEMENTS
# ============================================================

class InitierPaiementSerializer(serializers.Serializer):
    commande_id = serializers.UUIDField()
    operateur = serializers.ChoiceField(choices=Paiement.Operateur.choices)
    telephone = serializers.CharField(max_length=15)

    def validate_telephone(self, value):
        import re
        tel = value.replace('+', '').replace(' ', '')
        if not re.match(r'^(223)?[0-9]{8}$', tel):
            raise serializers.ValidationError(
                "Numéro malien invalide. Format attendu : +22376000000 ou 76000000"
            )
        return value


class PaiementSerializer(serializers.ModelSerializer):
    operateur_display = serializers.CharField(source='get_operateur_display', read_only=True)
    statut_display = serializers.CharField(source='get_statut_display', read_only=True)

    class Meta:
        model = Paiement
        fields = [
            'id', 'commande', 'operateur', 'operateur_display',
            'statut', 'statut_display', 
            'montant_client', 'commission_plateforme', 'montant_net_vendeur',
            'telephone_payeur',
            'reference_interne', 'transaction_id_operateur',
            'url_paiement', 'date_initiation', 'date_confirmation', 'notes',
        ]
        read_only_fields = fields


class PayoutSerializer(serializers.ModelSerializer):
    commande_numero = serializers.CharField(source='commande.numero', read_only=True)
    vendeur_username = serializers.SerializerMethodField()
    statut_display = serializers.CharField(source='get_statut_display', read_only=True)
    destination_list = serializers.SerializerMethodField()
    paiement_id = serializers.CharField(source='paiement.id', read_only=True)
    methode_transfert_display = serializers.CharField(source='get_methode_transfert_display', read_only=True)
    prochaine_tentative_in = serializers.SerializerMethodField()

    class Meta:
        model = Payout
        fields = [
            'id', 'commande', 'commande_numero', 'paiement', 'paiement_id',
            'vendeur', 'vendeur_username',
            'statut', 'statut_display', 
            'montant_brut', 'commission_plateforme', 'montant_net', 'devise', 
            'destination', 'destination_list',
            'reference_externe', 'message', 
            # Transfer tracking (nouveau)
            'methode_transfert', 'methode_transfert_display',
            'tentatives', 'derniere_tentative', 'prochaine_tentative', 'prochaine_tentative_in',
            'logs_transfert',
            # Dates
            'date_initiation', 'date_confirmation', 'date_paiement',
        ]
        read_only_fields = fields

    def get_vendeur_username(self, obj):
        return obj.vendeur.username if obj.vendeur else None

    def get_destination_list(self, obj):
        if not obj.destination:
            return []
        return [item.strip() for item in obj.destination.split(',') if item.strip()]
    
    def get_prochaine_tentative_in(self, obj):
        """Calcule le délai avant la prochaine tentative."""
        from django.utils import timezone
        if not obj.prochaine_tentative:
            return None
        delta = obj.prochaine_tentative - timezone.now()
        if delta.total_seconds() <= 0:
            return 0
        return int(delta.total_seconds())


# ============================================================
# DASHBOARD / RAPPORTS
# ============================================================

class StatsDashboardSerializer(serializers.Serializer):
    """Données du tableau de bord vendeur"""
    ventes_mois = serializers.DecimalField(max_digits=15, decimal_places=0)
    ventes_semaine = serializers.DecimalField(max_digits=15, decimal_places=0)
    nb_commandes_mois = serializers.IntegerField()
    ventes_par_categorie = serializers.ListField(child=serializers.DictField(), required=False)
    ventes_par_region = serializers.ListField(child=serializers.DictField(), required=False)
    paiements_par_operateur = serializers.ListField(child=serializers.DictField(), required=False)
    segmentation_clients = serializers.ListField(child=serializers.DictField(), required=False)
    nb_clients_actifs = serializers.IntegerField()
    nb_clients_total = serializers.IntegerField()
    nb_vendeurs = serializers.IntegerField()
    produits_stock_faible = serializers.IntegerField()
    produits_rupture = serializers.IntegerField()
    commandes_recentes = CommandeSerializer(many=True)
    top_produits = ProduitListSerializer(many=True)
    produits_en_stock = ProduitListSerializer(many=True)
    stock_forecast = serializers.ListField(child=serializers.DictField(), required=False)
    payouts_summary = serializers.DictField(required=False)
    clients_recents = ClientSerializer(many=True)
    utilisateurs = UserSerializer(many=True)
