from datetime import date

import pytest

from scripts.check_scan import judge

TODAY = date(2027, 1, 1)


def finding(name, severity, package="perl"):
    return {
        "name": name,
        "severity": severity,
        "attributes": [
            {"key": "package_name", "value": package},
            {"key": "package_version", "value": "1.0"},
        ],
    }


def scan(*findings, status="COMPLETE", counts=None):
    if counts is None:
        counts = {}
        for f in findings:
            counts[f["severity"]] = counts.get(f["severity"], 0) + 1
    return {
        "imageScanStatus": {"status": status},
        "imageScanFindings": {"findings": list(findings), "findingSeverityCounts": counts},
    }


def exception(**changes):
    return {"id": "CVE-1", "package": "perl", "reason": "未使用", "expires": "2027-01-31", **changes}


def passed(result, exceptions=()):
    return judge(result, list(exceptions), TODAY)[0]


def test_no_findings_passes():
    assert passed(scan())


def test_high_is_shown_but_does_not_block():
    ok, lines = judge(scan(finding("CVE-9", "HIGH")), [], TODAY)
    assert ok
    assert any("CVE-9" in line for line in lines)


def test_critical_blocks():
    assert not passed(scan(finding("CVE-1", "CRITICAL")))


def test_critical_with_valid_exception_passes():
    assert passed(scan(finding("CVE-1", "CRITICAL")), [exception()])


@pytest.mark.parametrize(
    "changes",
    [
        {"expires": "2026-12-31"},  # 期限切れ
        {"expires": "2028-01-01"},  # 長すぎる期限
        {"expires": "来月"},  # 日付ではない
        {"reason": ""},  # 理由なし
        {"package": "openssl"},  # 別の部品の例外
    ],
)
def test_bad_exception_blocks(changes):
    assert not passed(scan(finding("CVE-1", "CRITICAL")), [exception(**changes)])


def test_exception_is_valid_on_its_last_day():
    assert passed(scan(finding("CVE-1", "CRITICAL")), [exception(expires="2027-01-01")])


def test_unfinished_scan_blocks():
    assert not passed(scan(status="FAILED"))


def test_missing_findings_block():
    assert not passed(scan(counts={"CRITICAL": 2}))
