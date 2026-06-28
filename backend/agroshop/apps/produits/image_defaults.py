"""Fournit des images par défaut pour les produits sous forme de data-URI SVG colorés.

On génère des SVG attrayants avec des icônes représentatives de chaque catégorie de produit.
"""
from urllib.parse import quote


PRODUCT_SVG_ICONS = {
    'SEM-MIL-001': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#fef8e7"/>'
        '<g transform="translate(210, 140)">'
        '<circle cx="-40" cy="-20" r="25" fill="#f4c430"/>'
        '<circle cx="-35" cy="-45" r="20" fill="#ffd700"/>'
        '<circle cx="0" cy="-50" r="22" fill="#f4c430"/>'
        '<circle cx="35" cy="-45" r="20" fill="#ffd700"/>'
        '<circle cx="40" cy="-20" r="25" fill="#f4c430"/>'
        '<line x1="0" y1="0" x2="0" y2="35" stroke="#8b7355" stroke-width="6"/>'
        '</g></svg>'
    ),
    'SEM-SOR-002': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#e8f5e9"/>'
        '<g transform="translate(210, 140)">'
        '<path d="M -20,-40 Q -15,-20 -10,0 Q -5,10 0,15" stroke="#66bb6a" stroke-width="8" fill="none" stroke-linecap="round"/>'
        '<path d="M 0,-50 Q 5,-25 10,0 Q 12,10 15,20" stroke="#81c784" stroke-width="8" fill="none" stroke-linecap="round"/>'
        '<path d="M 20,-40 Q 18,-20 15,0 Q 12,10 10,20" stroke="#66bb6a" stroke-width="8" fill="none" stroke-linecap="round"/>'
        '<circle cx="0" cy="20" r="8" fill="#558b2f"/>'
        '</g></svg>'
    ),
    'ENG-DAP-003': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#fce4ec"/>'
        '<g transform="translate(210, 140)">'
        '<rect x="-20" y="-30" width="40" height="50" rx="5" fill="#42a5f5" opacity="0.8"/>'
        '<circle cx="-15" cy="-50" r="8" fill="#1e88e5"/>'
        '<circle cx="15" cy="-50" r="8" fill="#1e88e5"/>'
        '<text x="0" y="8" text-anchor="middle" font-size="20" font-weight="bold" fill="#1565c0">DAP</text>'
        '</g></svg>'
    ),
    'ENG-URE-004': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#f3e5f5"/>'
        '<g transform="translate(210, 140)">'
        '<circle cx="-20" cy="-15" r="18" fill="#ab47bc"/>'
        '<circle cx="20" cy="-15" r="18" fill="#ab47bc"/>'
        '<circle cx="0" cy="20" r="18" fill="#ab47bc"/>'
        '<text x="0" y="7" text-anchor="middle" font-size="18" font-weight="bold" fill="#fff">46%</text>'
        '</g></svg>'
    ),
    'SEM-NIE-005': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#fff3e0"/>'
        '<g transform="translate(210, 140)">'
        '<ellipse cx="-15" cy="-10" rx="12" ry="20" fill="#ff6f00"/>'
        '<ellipse cx="15" cy="-10" rx="12" ry="20" fill="#ff8f00"/>'
        '<ellipse cx="0" cy="15" rx="12" ry="20" fill="#ff6f00"/>'
        '<circle cx="-15" cy="-30" r="6" fill="#a1887f"/>'
        '<circle cx="15" cy="-30" r="6" fill="#a1887f"/>'
        '<circle cx="0" cy="35" r="6" fill="#a1887f"/>'
        '</g></svg>'
    ),
    'MAT-PUL-006': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#e0f2f1"/>'
        '<g transform="translate(210, 140)">'
        '<rect x="-12" y="-35" width="24" height="50" rx="3" fill="#0097a7"/>'
        '<circle cx="-8" cy="-45" r="6" fill="#00838f"/>'
        '<circle cx="8" cy="-45" r="6" fill="#00838f"/>'
        '<path d="M -15,15 L -20,30 M 0,18 L 0,35 M 15,15 L 20,30" stroke="#0097a7" stroke-width="3" stroke-linecap="round"/>'
        '</g></svg>'
    ),
    'PHY-GLY-007': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#e3f2fd"/>'
        '<g transform="translate(210, 140)">'
        '<rect x="-14" y="-30" width="28" height="45" rx="3" fill="#1976d2" opacity="0.9"/>'
        '<rect x="-12" y="-28" width="24" height="8" fill="#1565c0"/>'
        '<circle cx="-5" cy="-35" r="3" fill="#fff"/>'
        '<circle cx="5" cy="-35" r="3" fill="#fff"/>'
        '<path d="M -8,20 L -3,35 M 0,22 L 0,35 M 8,20 L 3,35" stroke="#1976d2" stroke-width="2"/>'
        '</g></svg>'
    ),
    'SEM-TOM-008': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#ffebee"/>'
        '<g transform="translate(210, 140)">'
        '<circle cx="-15" cy="-5" r="18" fill="#d32f2f"/>'
        '<circle cx="15" cy="-5" r="18" fill="#d32f2f"/>'
        '<circle cx="0" cy="18" r="18" fill="#d32f2f"/>'
        '<path d="M -3,-25 L 3,-25 L 5,-18 L 0,-20 L -5,-18 Z" fill="#558b2f"/>'
        '</g></svg>'
    ),
    'IRR-POM-009': (
        '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
        '<rect width="420" height="280" fill="#e0f7fa"/>'
        '<g transform="translate(210, 140)">'
        '<path d="M 0,-45 Q -15,-30 -15,-10 Q -15,10 0,25 Q 15,10 15,-10 Q 15,-30 0,-45" fill="#00bcd4"/>'
        '<circle cx="0" cy="0" r="6" fill="#fff" opacity="0.6"/>'
        '<circle cx="-8" cy="-15" r="4" fill="#fff" opacity="0.5"/>'
        '<circle cx="8" cy="5" r="4" fill="#fff" opacity="0.5"/>'
        '</g></svg>'
    ),
}

DEFAULT_PLACEHOLDER = (
    '<svg xmlns="http://www.w3.org/2000/svg" width="420" height="280" viewBox="0 0 420 280">'
    '<rect width="420" height="280" fill="#f5f5f5"/>'
    '<circle cx="210" cy="140" r="35" fill="#bdbdbd"/>'
    '<text x="210" y="155" text-anchor="middle" font-size="16" fill="#fff" font-weight="bold">Produit</text>'
    '</svg>'
)


def get_default_product_image_url(reference: str) -> str:
    """Renvoie un data-URI SVG coloré pour le produit.
    
    Chaque catégorie de produit a son propre design visuel attrayant.
    """
    svg = PRODUCT_SVG_ICONS.get(reference, DEFAULT_PLACEHOLDER)
    return 'data:image/svg+xml;charset=UTF-8,' + quote(svg)
