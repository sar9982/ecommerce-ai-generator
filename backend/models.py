from pydantic import BaseModel
from typing import Dict, List, Optional, Union

class ProductSpecs(BaseModel):
    marque: Optional[str] = None
    modele: Optional[str] = None
    autonomie: Optional[str] = None
    connectivite: Optional[str] = None
    reduction_bruit: Optional[str] = None
    compatibilite: Optional[List[str]] = None
    couleur: Optional[str] = None
    puissance: Optional[str] = None
    port_usb: Optional[bool] = None
    luminosite: Optional[str] = None
    consommation: Optional[str] = None

class ProductData(BaseModel):
    insufficient_data: bool = False
    nom_produit: Optional[str] = None
    resume_marketing: Optional[str] = None
    description_optimisee: Optional[str] = None
    caracteristiques: Optional[ProductSpecs] = None
    tags_seo: Optional[List[str]] = None
    categorie: Optional[str] = None

class AnalysisResponse(BaseModel):
    success: bool
    data: Optional[ProductData] = None
    error: Optional[str] = None
    raw_text: Optional[str] = None
    raw_image_text: Optional[str] = None
