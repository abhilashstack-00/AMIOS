from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "AMIOS Market Scanner + Discovery Engine (MVP)"}
