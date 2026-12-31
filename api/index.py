"""Sitenin API'si. Yerelde: uvicorn api.index:app --reload"""
from pathlib import Path
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Response

from faizsoku.bank import Assumptions, Bulletin
from faizsoku.comment import write_comment
from faizsoku.scenario import run
from faizsoku.store import connect_readonly, latest_period

DB = Path(__file__).parent.parent / "data" / "bddk.db"
GROUP = "mevduat_yabanci"
DEFAULTS = Assumptions()

app = FastAPI(title="Faiz Şoku", docs_url="/api/py/docs", openapi_url="/api/py/openapi.json")




def scenario(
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


Scenario = Annotated[dict, Depends(scenario)]


@app.get("/api/py/senaryo")
def get_scenario(result: Scenario) -> dict:
    return result


@app.get("/api/py/yorum")
def get_comment(result: Scenario, response: Response) -> dict:
    if round(result["change"], 1) == 0:
        raise HTTPException(422, "Bu senaryoda anlatılacak bir değişim yok")
    comment = write_comment(result)
    # Aynı senaryo için Gemini'ye günde bir kez gidilir; cevap gelmediyse birazdan yeniden denenir
    response.headers["Cache-Control"] = f"public, s-maxage={86400 if comment['model'] else 60}"
    return comment
