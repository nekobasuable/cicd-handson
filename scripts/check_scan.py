"""ECRの脆弱性検査の結果を見て、合格か不合格かを決める。

使い方: python scripts/check_scan.py scan.json security/exceptions.json

不合格（終了コード1）にするもの
- 検査が完了していない、または結果が欠けている
- 例外に載っていない、または期限が切れたCriticalがある
- 例外の書き方が正しくない
"""

import json
import sys
from datetime import date, datetime, timedelta, timezone

BLOCK = "CRITICAL"
SHOW = ("CRITICAL", "HIGH")
MAX_DAYS = 90  # 例外を認める期間の上限
JST = timezone(timedelta(hours=9))


def load_exceptions(items: list[dict], today: date) -> tuple[dict, list[str]]:
    """例外の一覧を読み、有効なものと、書き方の誤りを返す。"""
    valid, errors = {}, []
    for item in items:
        name = item.get("id", "（idなし）")
        missing = [k for k in ("id", "package", "reason", "expires") if not item.get(k)]
        if missing:
            errors.append(f"例外 {name}: {', '.join(missing)} がありません")
            continue
        try:
            expires = date.fromisoformat(item["expires"])
        except ValueError:
            errors.append(f"例外 {name}: expires は 2027-01-31 の形で書いてください")
            continue
        if expires > today + timedelta(days=MAX_DAYS):
            errors.append(f"例外 {name}: 期限は{MAX_DAYS}日以内にしてください")
            continue
        valid[(item["id"], item["package"])] = (expires, item["reason"])
    return valid, errors


def judge(scan: dict, exceptions: list[dict], today: date) -> tuple[bool, list[str]]:
    """合格ならTrue。あわせて、表示する行を返す。"""
    status = scan.get("imageScanStatus", {}).get("status")
    if status != "COMPLETE":
        return False, [f"不合格: 検査が完了していません（status={status}）"]

    result = scan["imageScanFindings"]
    findings = result.get("findings", [])
    counts = result.get("findingSeverityCounts", {})
    listed = sum(f["severity"] == BLOCK for f in findings)
    if listed != counts.get(BLOCK, 0):
        return False, [
            f"不合格: {BLOCK}の件数が合いません（集計{counts.get(BLOCK, 0)}、一覧{listed}）"
        ]

    valid, errors = load_exceptions(exceptions, today)
    lines = ["件数: " + "、".join(f"{k} {v}" for k, v in sorted(counts.items()))]
    lines += [f"不合格: {e}" for e in errors]
    passed = not errors
    used = set()

    for severity in SHOW:
        for f in (x for x in findings if x["severity"] == severity):
            attrs = {a["key"]: a.get("value", "") for a in f.get("attributes", [])}
            package = attrs.get("package_name", "")
            label = f"{severity} {f['name']}（{package} {attrs.get('package_version', '')}）"
            if severity != BLOCK:
                lines.append(f"参考: {label}")
                continue
            key = (f["name"], package)
            if key not in valid:
                passed = False
                lines.append(f"不合格: {label} 例外に載っていません")
                continue
            used.add(key)
            expires, reason = valid[key]
            if expires < today:
                passed = False
                lines.append(f"不合格: {label} 例外の期限切れ（{expires}まで）")
            else:
                lines.append(f"例外: {label} {expires}まで。理由: {reason}")

    for cve, package in sorted(set(valid) - used):
        lines.append(f"整理: 例外 {cve}（{package}）は検出されていません。削除できます")
    return passed, lines


def main() -> int:
    with open(sys.argv[1], encoding="utf-8") as f:
        scan = json.load(f)
    with open(sys.argv[2], encoding="utf-8") as f:
        exceptions = json.load(f)
    passed, lines = judge(scan, exceptions, datetime.now(JST).date())
    print("\n".join(lines))
    print("判定: 合格" if passed else "判定: 不合格")
    return 0 if passed else 1


if __name__ == "__main__":
    sys.exit(main())
