"""check_standards' brief form (D85), through the real service over the recorded stack. It is given
exactly when no tier is named for an initial listing and full_detail is false; GE's whole brief
result is written by hand; each brief tier agrees with its full tier for all seven companies, read
field by field rather than through brief_of; and every full result is today's to the byte."""

from __future__ import annotations

import hashlib
import json

import pytest

from listinglens.margin.kleene import Truth
from listinglens.margin.states import MarginState
from listinglens.tools.args import CheckStandardsArgs, brief_by_default
from listinglens.tools.models_brief import TierBriefView
from listinglens.tools.models_check import CheckStandardsResult
from listinglens.tools.models_tier import TierView
from listinglens.tools.view_brief import brief_of
from tests.check_brief_literals import GE_BRIEF
from tests.memo_results import texts
from tests.tools_stack import CIKS, recorded_service

Forms = dict[str, dict[str, CheckStandardsResult]]
CALLS: dict[str, dict[str, str | bool]] = {
    "brief": {"listing_type": "initial"},
    "full": {"listing_type": "initial", "full_detail": True},
    "named": {"listing_type": "initial", "tier": "capital"},
    "named_full": {"listing_type": "initial", "tier": "capital", "full_detail": True},
    "continued": {"listing_type": "continued"},
}
# The 42 check_standards texts of tests/memo_results.py at 2026-10-31, measured at 8772973 before
# D85, the two with no tier named for an initial listing now asked with full_detail.
FULL_DIGEST = "f17ed75c3940d74de120b31ca92457714bf3177c6533a1f1f341eeefd5ce105a"
DIGEST_CALLS = (
    "check_one",
    "check_cap",
    "check_init_one",
    "check_dir",
    "check_three",
    "check_spac",
)


@pytest.fixture(scope="module")
def forms(tmp_path_factory: pytest.TempPathFactory) -> Forms:
    found: Forms = {}
    with recorded_service(tmp_path_factory.mktemp("brief")) as (service, _, _):
        for label, cik in CIKS.items():
            found[label] = {
                name: service.check_standards(
                    CheckStandardsArgs.model_validate(
                        {"cik": str(cik), "pathway": "traditional_ipo", **fields}
                    )
                )
                for name, fields in CALLS.items()
            }
    return found


def test_ge_s_brief_result_is_the_hand_written_one(forms: Forms) -> None:
    assert json.loads(forms["ge"]["brief"].model_dump_json(by_alias=True)) == GE_BRIEF


@pytest.mark.parametrize("label", list(CIKS))
def test_only_an_initial_listing_with_no_tier_and_no_full_detail_is_brief(
    forms: Forms, label: str
) -> None:
    for name, result in forms[label].items():
        brief = [isinstance(tier, TierBriefView) for tier in result.tiers]
        assert brief == [name == "brief"] * len(result.tiers), name
    assert len(forms[label]["brief"].tiers) == 3


def test_brief_by_default_is_decided_by_the_arguments_alone() -> None:
    for fields, expected in (
        ({"listing_type": "initial"}, True),
        ({"listing_type": "initial", "full_detail": True}, True),
        ({"listing_type": "initial", "tier": "global"}, False),
        ({"listing_type": "continued"}, False),
        ({"listing_type": "continued", "tier": "global"}, False),
    ):
        args = CheckStandardsArgs.model_validate({"cik": "1", "pathway": "spac_ipo", **fields})
        assert brief_by_default(args) is expected, fields


def _ids(tier: TierView, part: str) -> list[str]:
    requirements = tier.common if part == "common" else ()
    for standard in tier.standards:
        if standard.standard_id == part:
            requirements = standard.requirements
    return [rule for item in requirements for branch in item.branches for rule in branch.rule_ids]


def _agree(brief: TierBriefView, full: TierView) -> None:
    for name in ("tier", "selected_by_tickers", "rules_in_force", "note", "verdict"):
        assert getattr(brief, name) == getattr(full, name), name
    assert brief.reported_financials == full.reported_financials
    assert brief.reported_financials_caveat == full.reported_financials_caveat
    assert len(brief.findings) == len(full.findings)
    for short, whole in zip(brief.findings, full.findings, strict=True):
        shown = short.model_dump(exclude={"rule_citation"})
        assert shown == whole.model_dump(exclude={"rule_citation"})
        cited = whole.rule_citation
        assert (short.rule_citation.section, short.rule_citation.url) == (cited.section, cited.url)
        assert short.rule_citation.quoted_text == cited.quoted_text
    assert list(brief.common_rule_ids) == _ids(full, "common")
    assert [s.standard_id for s in brief.standards] == [s.standard_id for s in full.standards]
    for standard, whole_standard in zip(brief.standards, full.standards, strict=True):
        assert (standard.name, standard.value, standard.thin) == (
            whole_standard.name,
            whole_standard.value,
            whole_standard.thin,
        )
        assert standard.reported_financials == whole_standard.reported_financials
        assert list(standard.rule_ids) == _ids(full, standard.standard_id)
    missing = {item.rule_id: item for item in full.not_measured}
    grouped = [rule for group in brief.not_measured for rule in group.rule_ids]
    assert sorted(grouped) == sorted(missing)
    firsts = [group.rule_ids[0] for group in brief.not_measured]
    order = list(missing)
    assert firsts == sorted(firsts, key=order.index)  # groups in the order of their first rule
    for group in brief.not_measured:
        assert list(group.rule_ids) == sorted(group.rule_ids, key=order.index)
        for rule in group.rule_ids:
            item = missing[rule]
            assert (item.primary, item.measures, item.missing_inputs) == (
                group.primary,
                group.measures,
                group.missing_inputs,
            )
    keys = [(g.primary, g.measures, g.missing_inputs) for g in brief.not_measured]
    assert len(keys) == len(set(keys))  # one group for each thing missing


@pytest.mark.parametrize("label", list(CIKS))
def test_each_brief_tier_agrees_with_its_full_tier(forms: Forms, label: str) -> None:
    pairs = zip(forms[label]["brief"].tiers, forms[label]["full"].tiers, strict=True)
    for brief, full in pairs:
        assert isinstance(brief, TierBriefView) and isinstance(full, TierView)
        _agree(brief, full)
    brief_top = forms[label]["brief"].model_dump(exclude={"tiers"})
    assert brief_top == forms[label]["full"].model_dump(exclude={"tiers"})


def test_brief_of_carries_each_mirrored_field_whatever_its_value(forms: Forms) -> None:
    # No recorded standard is ever true or thin and every recorded rule is verified, so a copy
    # written as a constant would agree with every recorded tier. These values are set by hand.
    full = next(t for t in forms["luckin"]["full"].tiers if isinstance(t, TierView) and t.standards)
    at = next(i for i, item in enumerate(full.findings) if item.state is not MarginState.AT_RISK)
    assert full.standards[0].value is not Truth.TRUE and not full.standards[0].thin
    assert full.findings[at].rule_verified
    standard = full.standards[0].model_copy(update={"value": Truth.TRUE, "thin": True})
    changed = {"rule_verified": False, "state": MarginState.AT_RISK}
    findings = list(full.findings)
    findings[at] = findings[at].model_copy(update=changed)
    update = {"standards": (standard, *full.standards[1:]), "findings": tuple(findings)}
    tier = full.model_copy(update=update)
    brief = brief_of(tier)
    assert (brief.standards[0].value, brief.standards[0].thin) == (Truth.TRUE, True)
    assert (brief.findings[at].rule_verified, brief.findings[at].state) == (
        False,
        MarginState.AT_RISK,
    )
    _agree(brief, tier)


def test_every_full_result_is_today_s_to_the_byte() -> None:
    recorded = texts()
    digest = hashlib.sha256()
    for label in CIKS:
        for name in DIGEST_CALLS:
            digest.update(f"{label}/{name}\n".encode())
            digest.update(recorded[label][name].encode())
            digest.update(b"\n")
    assert digest.hexdigest() == FULL_DIGEST
