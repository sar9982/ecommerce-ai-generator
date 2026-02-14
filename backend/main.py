from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
import os
import shutil
import logging
from typing import Optional

from models import AnalysisResponse, ProductData
import utils

app = FastAPI(title="E-commerce AI Data Generator")

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler("app.log"), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

MAX_FILE_SIZE = 5 * 1024 * 1024
UPLOAD_DIR = "uploads"
os.makedirs(UPLOAD_DIR, exist_ok=True)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.post("/analyze", response_model=AnalysisResponse)
async def analyze_product(
    text: Optional[str] = Form(None),
    image: Optional[UploadFile] = File(None)
):
    if not text and not image:
        raise HTTPException(status_code=400, detail="Veuillez fournir du texte ou une image.")

    extracted_image_text = ""
    if image:
        if not image.content_type.startswith("image/"):
            raise HTTPException(status_code=400, detail="Le fichier doit être une image.")
            
        file_path = os.path.join(UPLOAD_DIR, image.filename)
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(image.file, buffer)
        
        extracted_image_text = utils.extract_text_from_image(file_path)
        os.remove(file_path)

    cleaned_source_text = utils.clean_text(text or "")
    cleaned_image_text = utils.clean_text(extracted_image_text)
    
    if not cleaned_source_text and not cleaned_image_text:
        return AnalysisResponse(success=False, error="Contenu insuffisant pour l'analyse.")

    try:
        # Appel LLM avec les deux sources séparées comme demandé par le nouveau prompt
        llm_output = utils.call_llm(text_brut=cleaned_source_text, text_image=cleaned_image_text)
        product_json = utils.parse_llm_response(llm_output)
        
        if "insufficient_data" not in product_json:
            product_json["insufficient_data"] = False
            
        return AnalysisResponse(
            success=True,
            data=ProductData(**product_json),
            raw_text=cleaned_source_text,
            raw_image_text=cleaned_image_text
        )
    except Exception as e:
        logger.error(f"Error: {e}")
        return AnalysisResponse(success=False, error=str(e))

@app.get("/health")
async def health_check():
    return {"status": "ok"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
