from fastapi import APIRouter

from app.db.session import storage_info

router = APIRouter(tags=["System"])


@router.get("/", include_in_schema=False)
def home():
    return {"status": "ok", "message": "SEO Toolkit is running", "version": "0.2.0"}


@router.get("/health")
def health():
    return storage_info()
