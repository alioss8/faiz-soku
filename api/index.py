"""Sitenin API'si. Yerelde: uvicorn api.index:app --reload"""
from pathlib import Path
from typing import Annotated

from fastapi import FastAPI, HTTPException, Query, Response

from faizsoku.ask import BadQuestion, NoAnswer, read_question
from faizsoku.bank import Assumptions, Bulletin
from faizsoku.scenario import run
from faizsoku.store import connect_readonly, latest_period

DB = Path(__file__).parent.parent / "data" / "bddk.db"
GROUP = "mevduat_yabanci"
DEFAULTS = Assumptions()

app = FastAPI(title="Faiz Şoku", docs_url="/api/py/docs", openapi_url="/api/py/openapi.json")



@app.get("/api/py/senaryo")
def get_scenario(
    shock_bp: Annotated[int, Query(ge=-2000, le=2000, description="Faiz değişimi, baz puan")] = 0,
    deposit_beta: Annotated[float, Query(ge=0, le=1.2)] = DEFAULTS.deposit_beta,
    card_beta: Annotated[float, Query(ge=0, le=1)] = DEFAULTS.card_beta,
    floating_securities: Annotated[float, Query(ge=0, le=1)] = DEFAULTS.floating_securities,
    commercial_term: Annotated[int, Query(ge=1, le=36)] = DEFAULTS.commercial_term,
) -> dict:
    db = connect_readonly(DB)
    try:
        assumptions = Assumptions(
            deposit_beta=deposit_beta,
            card_beta=card_beta,
            floating_securities=floating_securities,
            commercial_term=commercial_term,
        )
        return run(Bulletin(db, GROUP, latest_period(db, GROUP)), shock_bp, assumptions)
    finally:
        db.close()


@app.get("/api/py/soru")
def get_question(
    response: Response,
    question: Annotated[str, Query(min_length=3, max_length=300)],
    shock_bp: Annotated[int, Query(ge=-2000, le=2000, description="Ekrandaki faiz değişimi")] = 0,
) -> dict:
    """Soruyu senaryo ayarlarına çevirir, hesabı yapmaz."""
    try:
        reading = read_question(question, shock_bp)
    except BadQuestion as error:
        raise HTTPException(400, str(error)) from error
    except NoAnswer as error:
        raise HTTPException(503, "Soru şu an okunamıyor. Sürgüleri kullanabilirsin.") from error
    # Aynı soru için Gemini'ye günde bir kez gidilir, ücretsiz kota çabuk bitmesin
    response.headers["Cache-Control"] = "public, s-maxage=86400"
    return reading
