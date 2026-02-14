# 🛍 E-commerce AI Data Generator

Transformez des fiches produits non structurées (texte brut ou images)
en **JSON structuré prêt pour l'e-commerce** grâce à Ollama et FastAPI.

------------------------------------------------------------------------

## 🚀 Fonctionnalités

-   Extraction intelligente via llama3.1
-   Génération JSON optimisée
-   Support image + OCR (Tesseract)
-   Interface moderne (mode clair / sombre)
-   Auto-sauvegarde navigateur
-   Bouton reset rapide

------------------------------------------------------------------------

## 🏗 Architecture

Frontend (HTML/CSS/JS) ↓ FastAPI Backend ↓ Ollama (llama3.1) ↓ JSON
structuré

------------------------------------------------------------------------

# ⚙️ Installation Complète

## 1️⃣ Installer Ollama

Télécharger depuis : https://ollama.com

Puis installer le modèle :

    ollama pull llama3.1

------------------------------------------------------------------------

## 2️⃣ Cloner le projet

    git clone https://github.com/sar9982/ecommerce-ai-generator.git
    cd ecommerce-ai-generator

------------------------------------------------------------------------

## 3️⃣ Installer les dépendances

    pip install -r requirements.txt

------------------------------------------------------------------------

## 4️⃣ Installer Tesseract OCR

### Windows

Installer Tesseract et ajouter son chemin dans les variables
d'environnement.

### Linux

    sudo apt install tesseract-ocr

### Mac

    brew install tesseract

------------------------------------------------------------------------

# ▶ Lancer l'application

## Windows (PowerShell)

    $env:OLLAMA_MODEL='llama3.1'; python backend/main.py

## Linux / Mac

    OLLAMA_MODEL='llama3.1' python backend/main.py

------------------------------------------------------------------------

Puis ouvrir :

    frontend/index.html

dans votre navigateur.

------------------------------------------------------------------------

# ⚡ Optimisation des performances

-   Premier appel plus lent (chargement du modèle en RAM)
-   Utiliser un GPU Nvidia ou Apple Silicon pour accélération
-   Réduire max_tokens dans le backend si nécessaire

------------------------------------------------------------------------

# 📦 Exemple de sortie JSON

{ "name": "Chaussures Running Nike", "brand": "Nike", "price": 89.99,
"currency": "EUR", "category": "Sport", "description": "Chaussures
légères adaptées au running." }

------------------------------------------------------------------------

# 🔮 Améliorations futures

-   Export direct vers Shopify
-   Validation automatique des champs
-   API REST publique
-   Cache intelligent des réponses
