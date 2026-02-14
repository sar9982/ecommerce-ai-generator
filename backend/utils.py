import pytesseract
from PIL import Image, ImageEnhance, ImageFilter
import requests
import json
import os
import re
import logging
from typing import Dict, Any, List, Optional

# Configuration
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.1")

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.INFO)

def extract_text_from_image(image_path: str) -> str:
    """Extract text from an image using Tesseract OCR with pre-processing."""
    try:
        img = Image.open(image_path)
        img = img.convert('L')  # Grayscale
        img = img.filter(ImageFilter.SHARPEN)
        enhancer = ImageEnhance.Contrast(img)
        img = enhancer.enhance(2.0)
        text = pytesseract.image_to_string(img, lang='fra+eng')
        return text.strip()
    except Exception as e:
        logger.error(f"OCR Error: {e}")
        return ""

def clean_text(text: str) -> str:
    """Basic text cleaning and normalization."""
    if not text:
        return ""
    text = re.sub(r'[^\w\s\d.,!?;:()€$%-]', ' ', text)
    text = re.sub(r'\s+', ' ', text)
    return text.strip()

# ----------------------------
# Improved LLM prompt + call
# ----------------------------
def build_prompts(text_brut: str, text_image: str) -> Dict[str, str]:
    """Return system and user prompts (improved, anti-hallucination)."""
    combined_preview = (text_brut or "") + " " + (text_image or "")
    # system prompt: be deterministic
    system_prompt = (
        "Tu es un expert senior en e-commerce et en extraction de fiches produits. "
        "Tu travailles de façon déterministe : NE RIEN INVENTER, préférer null plutôt que de deviner, "
        "et produire uniquement un JSON valide correspondant au schéma demandé."
    )

    # user prompt: strengthened rules (explicit presence required)
    user_prompt = f"""
Tu dois analyser EXCLUSIVEMENT les deux textes fournis (TEXTE SOURCE et TEXTE IMAGE).
Tu ne dois utiliser AUCUNE connaissance externe ni compléter des champs absents.
Une valeur est considérée valide seulement si sa chaîne de caractères apparaît explicitement
dans le TEXTE SOURCE ou dans le TEXTE IMAGE (match case-insensitive partiel autorisé).
Si l'information n'est pas présente textuellement → mettre null.

Produis UNIQUEMENT un JSON strict suivant le schéma EXACT ci-dessous (aucun texte hors JSON) :

{{
  "insufficient_data": boolean,
  "nom_produit": string,
  "resume_marketing": string,
  "description_optimisee": string,
  "caracteristiques": {{
    "marque": string | null,
    "modele": string | null,
    "autonomie": string | null,
    "connectivite": string | null,
    "reduction_bruit": string | null,
    "compatibilite": array | null,
    "couleur": string | null,
    "puissance": string | null,
    "port_usb": boolean | null,
    "luminosite": string | null,
    "consommation": string | null
  }},
  "tags_seo": array,
  "categorie": string
}}

RÈGLES STRICTES :
1) nom_produit : DOIT commencer par la catégorie (ex: "Casque Bluetooth ...", "Lampe de bureau LED ...").
   Inclure la marque et le modèle uniquement s'ils sont présents textuellement.
2) resume_marketing : 1 phrase, maximum 20 mots, axée sur les bénéfices (pas une liste de specs).
3) description_optimisee : fluide, inclure UNIQUEMENT les caractéristiques textuellement présentes,
   les avantages pour l'utilisateur et le contexte d'utilisation s'ils sont cités.
4) Champs techniques : renseigner UNIQUEMENT si le texte contient explicitement la donnée.
   Sinon → null.
5) port_usb : true seulement si le texte contient "usb" (ou "port USB") (case-insensitive). Sinon → null.
6) tags_seo : EXACTEMENT 5 tags ; 2-4 mots par tag ; minuscules ; basés sur des lexèmes présents dans les textes.
7) categorie : format hiérarchique (ex: "Electronique > Audio > Casques") ; si non identifiable → "Autres".
8) Si le produit n'est pas identifiable ou les informations sont insuffisantes → "insufficient_data": true.
9) Réponds UNIQUEMENT avec le JSON final (strict, bien formé).

TEXTE SOURCE :
\"\"\"
{text_brut}
\"\"\"

TEXTE IMAGE (OCR / Vision) :
\"\"\"
{text_image}
\"\"\"
"""
    # For safety, truncate preview if very long (not sent to LLM, but useful for logs)
    logger.debug("Combined preview (first 300 chars): %s", combined_preview[:300])
    return {"system": system_prompt, "user": user_prompt}

def call_llm(text_brut: str, text_image: str = "") -> str:
    """Call Ollama with improved deterministic settings and the strengthened prompt."""
    prompts = build_prompts(text_brut, text_image)
    payload = {
        "model": OLLAMA_MODEL,
        "messages": [
            {"role": "system", "content": prompts["system"]},
            {"role": "user", "content": prompts["user"]}
        ],
        "stream": False,
        "format": "json",
        "options": {
            # make deterministic
            "temperature": 0.0,
            # ensure enough tokens for detailed JSON
            "num_predict": 1500
        }
    }

    try:
        response = requests.post(OLLAMA_URL, json=payload, timeout=120)
        response.raise_for_status()
        result = response.json()
        return result.get("message", {}).get("content", "")
    except Exception as e:
        logger.error(f"Erreur Ollama Chat: {e}")
        raise Exception(f"Erreur de communication avec l'IA: {str(e)}")

# ----------------------------
# Parsing + Post-processing
# ----------------------------
def _ensure_schema_keys(d: Dict[str, Any]) -> Dict[str, Any]:
    """Ensure top-level keys and caracteristiques keys exist."""
    schema = {
        "insufficient_data": None,
        "nom_produit": None,
        "resume_marketing": None,
        "description_optimisee": None,
        "caracteristiques": {
            "marque": None, "modele": None, "autonomie": None, "connectivite": None,
            "reduction_bruit": None, "compatibilite": None, "couleur": None,
            "puissance": None, "port_usb": None, "luminosite": None, "consommation": None
        },
        "tags_seo": None,
        "categorie": None
    }
    # merge shallow
    out = {}
    for k, v in schema.items():
        if k != "caracteristiques":
            out[k] = d.get(k, v)
        else:
            # caracteristiques
            cc = d.get("caracteristiques", {}) or {}
            out["caracteristiques"] = {}
            for ck, cv in schema["caracteristiques"].items():
                out["caracteristiques"][ck] = cc.get(ck, cv)
    return out

def _token_candidates_from_text(text: str) -> List[str]:
    """Extract candidate keywords (clean, unique) from source texts for tag fallback."""
    text = (text or "").lower()
    # simple tokenization: words + common multiword phrases
    candidates = []
    # common multiword candidates
    phrases = ["réduction de bruit", "noise cancelling", "autonomie longue", "port usb", "luminosité réglable", "3 niveaux"]
    for p in phrases:
        if p in text and p not in candidates:
            candidates.append(p)
    # single words
    words = re.findall(r'\b[a-zàâçéèêëîïôûùüÿñæœ0-9]{2,}\b', text)
    for w in words:
        if w not in candidates:
            candidates.append(w)
        if len(candidates) >= 50:
            break
    return candidates

def normalize_tags(tags: Optional[List[str]], combined_text: str) -> List[str]:
    """Ensure exactly 5 tags, lowercase, 2-4 words each, based on model output or fallback."""
    combined_text = combined_text.lower()
    if not tags:
        tags = []
    # sanitize
    sanitized = []
    for t in tags:
        t = t.strip().lower()
        t = re.sub(r'[^a-z0-9àâçéèêëîïôûùüÿñæœ\s\-]', '', t)
        t = re.sub(r'\s+', ' ', t).strip()
        if t and 2 <= len(t) <= 40:
            sanitized.append(t)
    # remove duplicates while preserving order
    seen = set()
    final = []
    for t in sanitized:
        if t not in seen:
            seen.add(t)
            final.append(t)
    # pad from combined_text candidates if less than 5
    if len(final) < 5:
        candidates = _token_candidates_from_text(combined_text)
        for cand in candidates:
            if cand in final:
                continue
            # prefer short multiword tags 2-4 words
            words = cand.split()
            if 1 <= len(words) <= 4:
                final.append(cand)
            if len(final) >= 5:
                break
    # trim to 5
    final = final[:5]
    # ensure final tags are lowercase and 2-4 words
    def shortify(t):
        parts = t.split()
        if len(parts) > 4:
            return " ".join(parts[:4])
        return t
    final = [shortify(t) for t in final]
    return final

def infer_category(combined_text: str, current: Optional[str]) -> str:
    """Infer hierarchical category from keywords if current is None or not hierarchical."""
    if current:
        # ensure hierarchical format
        if ">" in current:
            return current
        # try to normalize single-word category
        cur = current.strip().title()
        return cur
    text = combined_text.lower()
    if any(k in text for k in ["casque", "headphone", "headphones"]):
        return "Electronique > Audio > Casques"
    if any(k in text for k in ["lampe", "lamp", "light"]):
        return "Maison > Eclairage > Lampes de bureau"
    if any(k in text for k in ["t-shirt", "tee", "tee-shirt"]):
        return "Mode > Vêtements > T-shirts"
    if any(k in text for k in ["montre", "watch"]):
        return "Electronique > Objets connectes > Montres"
    return "Autres"

def enforce_nom_produit(parsed: dict, combined_text: str) -> str:
    """Ensure nom_produit exists and follows 'category + brand + model' if possible."""
    name = parsed.get("nom_produit") or ""
    if name and name.strip():
        return name.strip()
    # try to build from category + marque + modele
    cat = parsed.get("categorie") or ""
    brand = parsed.get("caracteristiques", {}).get("marque")
    model = parsed.get("caracteristiques", {}).get("modele")
    if cat:
        # take first segment as readable category name
        short_cat = cat.split(">")[-1].strip() if ">" in cat else cat
        parts = [short_cat]
        if brand:
            parts.append(brand)
        if model:
            parts.append(model)
        return " ".join(parts)
    # fallback: take first 6 words from description
    desc = parsed.get("description_optimisee") or ""
    words = re.findall(r'\w+', desc)
    return " ".join(words[:6]).strip() if words else "produit"

def truncate_resume(resume: Optional[str]) -> str:
    """Enforce 1 sentence, <=20 words."""
    if not resume:
        return ""
    # remove newlines
    resume = resume.replace("\n", " ").strip()
    # take first sentence if multiple
    parts = re.split(r'[.!?]', resume)
    first = parts[0].strip()
    words = first.split()
    if len(words) <= 20:
        return first if first.endswith('.') else first + '.'
    return " ".join(words[:20]).rstrip() + '.'

def post_process(parsed: Dict[str, Any], text_brut: str, text_image: str) -> Dict[str, Any]:
    """Validate and normalize the parsed JSON using the source texts."""
    combined = (text_brut or "") + " " + (text_image or "")
    combined_l = combined.lower()
    parsed = _ensure_schema_keys(parsed)

    # 1) port_usb: enforce null unless 'usb' present in source
    port_usb = parsed["caracteristiques"].get("port_usb")
    if isinstance(port_usb, bool):
        if "usb" not in combined_l:
            logger.info("port_usb unset because 'usb' not present in source text.")
            parsed["caracteristiques"]["port_usb"] = None
    else:
        parsed["caracteristiques"]["port_usb"] = None if "usb" not in combined_l else parsed["caracteristiques"]["port_usb"]

    # 2) connectivite vs compatibilite normalization
    conn = parsed["caracteristiques"].get("connectivite") or ""
    comp = parsed["caracteristiques"].get("compatibilite")
    # if connectivite contains platforms like ios/android, move them to compatibilite
    if conn:
        conn_l = conn.lower()
        platforms = []
        for p in ["ios", "android", "windows", "macos"]:
            if p in conn_l:
                platforms.append(p.upper() if p != 'macos' else 'macOS')
        # remove platform names from connectivite if needed
        if platforms:
            parsed["caracteristiques"]["compatibilite"] = (comp or []) + platforms
            # remove platform mentions from connectivite value
            cleaned = re.sub(r'\b(iOS|Android|windows|macos|macOS)\b', '', conn, flags=re.IGNORECASE).strip()
            parsed["caracteristiques"]["connectivite"] = cleaned or None
    # If no connectivite given but 'bluetooth' present in text -> set 'Bluetooth'
    if not parsed["caracteristiques"].get("connectivite") and "bluetooth" in combined_l:
        parsed["caracteristiques"]["connectivite"] = "Bluetooth"

    # 3) fill port_usb True if text contains 'usb' and parsed left null
    if parsed["caracteristiques"].get("port_usb") is None and "usb" in combined_l:
        parsed["caracteristiques"]["port_usb"] = True

    # 4) luminosite, consommation, autonomie: ensure they come from text
    for key in ["luminosite", "consommation", "autonomie", "couleur"]:
        val = parsed["caracteristiques"].get(key)
        if val:
            # validate presence of a key token from val in combined text
            sample = str(val).lower()
            if not any(token in combined_l for token in sample.split()[:3]):
                logger.info("Clearing '%s' because not found verbatim in source.", key)
                parsed["caracteristiques"][key] = None

    # 5) compatibilite: convert empty list to null
    comp_val = parsed["caracteristiques"].get("compatibilite")
    if isinstance(comp_val, list):
        comp_val = [c for c in comp_val if c]
        parsed["caracteristiques"]["compatibilite"] = comp_val if comp_val else None

    # 6) tags seo enforcement
    tags = parsed.get("tags_seo") or []
    parsed["tags_seo"] = normalize_tags(tags, combined)

    # 7) categorie inference/fix
    parsed["categorie"] = infer_category(combined, parsed.get("categorie"))

    # 8) nom_produit enforcement
    parsed["nom_produit"] = enforce_nom_produit(parsed, combined)

    # 9) resume marketing: truncate/enforce rules
    parsed["resume_marketing"] = truncate_resume(parsed.get("resume_marketing") or "")

    # 10) description_optimisee: ensure non-empty; if empty, attempt to create short e-commerce description from text
    desc = parsed.get("description_optimisee")
    if not desc or len(str(desc).strip()) < 10:
        # Build a minimal description from available facts
        parts = []
        if parsed["caracteristiques"].get("connectivite"):
            parts.append(f"{parsed['caracteristiques']['connectivite']}")
        if parsed["caracteristiques"].get("autonomie"):
            parts.append(f"autonomie {parsed['caracteristiques']['autonomie']}")
        if parsed["caracteristiques"].get("reduction_bruit"):
            parts.append("réduction de bruit active")
        # context: find words like 'travail', 'voyage', 'bureau', 'chambre'
        context = None
        for k in ["travail", "voyage", "bureau", "chambre", "maison", "étude"]:
            if k in combined_l:
                context = k
                break
        if parts:
            sentence = " ".join(parts)
            if context:
                parsed["description_optimisee"] = f"Idéal pour {context}, {sentence}."
            else:
                parsed["description_optimisee"] = f"{sentence}."
        else:
            parsed["description_optimisee"] = (combined.strip()[:250] + '...') if combined else ""

    # 11) ensure sufficient_data is false if we have at least a nom_produit or core facts
    if parsed.get("insufficient_data") is None:
        core = any([
            parsed.get("nom_produit"),
            parsed["caracteristiques"].get("marque"),
            parsed["caracteristiques"].get("modele"),
            parsed["caracteristiques"].get("autonomie"),
            parsed["caracteristiques"].get("connectivite")
        ])
        parsed["insufficient_data"] = False if core else True

    # 12) final ensure: all caracteristiques keys exist
    parsed = _ensure_schema_keys(parsed)
    return parsed

def parse_llm_response(response_text: str) -> dict:
    """Parse the JSON with robustness."""
    if not response_text:
        raise Exception("L'IA a renvoyé une réponse vide.")
    try:
        # remove triple-backtick fences if present
        clean_response = re.sub(r'```(?:json)?\s*|\s*```', '', response_text).strip()
        start_idx = clean_response.find('{')
        end_idx = clean_response.rfind('}')
        if start_idx != -1 and end_idx != -1:
            json_str = clean_response[start_idx:end_idx+1]
            parsed = json.loads(json_str)
            return parsed
        return json.loads(clean_response)
    except Exception as e:
        logger.error(f"Erreur parsing: {e}; response_text snippet: {response_text[:400]}")
        raise Exception("Format JSON invalide reçu de l'IA.")

# ----------------------------
# High-level helper that calls LLM and returns normalized JSON
# ----------------------------
def extract_product_json(text_brut: str, text_image: str = "") -> Dict[str, Any]:
    """Main entry: call LLM and return a validated, normalized JSON dict."""
    text_brut = clean_text(text_brut)
    text_image = clean_text(text_image)
    combined = (text_brut or "") + " " + (text_image or "")
    raw = call_llm(text_brut, text_image)
    parsed = parse_llm_response(raw)
    normalized = post_process(parsed, text_brut, text_image)
    return normalized

# ----------------------------
# Example quick test (comment/uncomment when using)
# ----------------------------
if __name__ == "__main__":
    sample_text = "Lampe de bureau LED moderne. 3 niveaux de luminosité. Port USB intégré. Faible consommation. Convient pour bureau ou chambre."
    sample_image_text = ""
    out = extract_product_json(sample_text, sample_image_text)
    print(json.dumps(out, ensure_ascii=False, indent=2))