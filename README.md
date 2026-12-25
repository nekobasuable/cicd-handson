# cicd-handson

架空の銀行の振込手数料APIを使って、CI/CDを学ぶためのリポジトリです。
実在の企業・案件の情報は含みません。

| パス | 返すもの |
|---|---|
| `/health` | 動いているか |
| `/version` | 動いている版と環境 |
| `/fee?amount=30000` | 振込手数料 |

## テスト

    python -m venv .venv
    .venv/bin/pip install -r requirements-dev.txt
    .venv/bin/python -m pytest

## 起動

    docker build -t cicd-handson:local .
    docker run --rm -p 8080:8080 -e APP_VERSION=0.1.0 cicd-handson:local
