"""架空の銀行の振込手数料を返す、学習用のAPI。"""

import os

from fastapi import FastAPI, Query

app = FastAPI(title="cicd-handson")


def calc_fee(amount: int) -> int:
    """振込額が3万円未満なら220円、3万円以上なら440円。"""
    return 220 if amount < 30_000 else 440


@app.get("/health")
def health() -> dict[str, str]:
    """ロードバランサーやECSが「動いているか」を確かめる窓口。"""
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    """今どの版が、どの環境で動いているかを返す。"""
    return {
        "version": os.getenv("APP_VERSION", "local"),
        "environment": os.getenv("APP_ENV", "local"),
    }


@app.get("/fee")
def fee(amount: int = Query(gt=0, description="振込額（円）")) -> dict[str, int]:
    return {"amount": amount, "fee": calc_fee(amount)}
