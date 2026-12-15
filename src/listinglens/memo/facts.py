from __future__ import annotations

from typing import Annotated, Final, Literal, get_args

from pydantic import (
    BaseModel,
    Field,
    SerializerFunctionWrapHandler,
    model_serializer,
    model_validator,
)

from listinglens.core.errors import FactInvalid
from listinglens.memo import counts, rules
from listinglens.memo.citations import CitationId, FactCitation, citation_id
from listinglens.memo.fact_value import FactValue
from listinglens.memo.facts_v2 import check_v2
from listinglens.memo.ids import expected_id, slug
from listinglens.memo.quotes import FlagQuote
from listinglens.memo.values import (
    ConditionValue,
    CountValue,
    FactId,
    FigureValue,
    FilingValue,
    FindingValue,
    NotMeasuredValue,
)
from listinglens.memo.vocab import V1_KINDS, FactKind, Lead
from listinglens.tools.echo import TOOL_CONFIG

# A fact and a fact set (D64). A fact is one statement of the memo with a stable id, a closed kind,
# a lead mark, its place in the reading order, one typed value and at least one citation. The fact
# set holds every citation once under the hash of its canonical form and checks everything a
# builder could get wrong. Nothing here depends on the day, the clock or the run: only citation
# ids hash run-dependent content (a directory stamp), and no fact's id, kind, lead, order or value
# does. A memo-facts-v2 set (D88) also holds the company, its route and its red flags, and the
# quote table of its flags, which no fact holds and the writer never sees.
RESTING: Final = frozenset({"count", "route_question"})
V1_REFUSED: Final = "memo-facts-v1 holds no v2 kind and no v2 field"
FLAG_COUNTS: Final = ("flags.", "context.")  # the counts of a v2 set's red flags


class Fact(BaseModel):
    model_config = TOOL_CONFIG

    id: FactId
    kind: FactKind
    lead: Lead
    order: Annotated[int, Field(ge=0)]
    value: FactValue
    citations: Annotated[tuple[CitationId, ...], Field(min_length=1)]
    rests_on: tuple[FactId, ...] = ()

    @model_validator(mode="after")
    def _its_own_rules(self) -> Fact:
        if self.value.type != self.kind:
            raise FactInvalid(self.id, "the value is not of this kind")
        if self.lead != rules.expected_lead(self.kind, self.value):
            raise FactInvalid(self.id, "the lead mark does not fit the kind")
        if list(self.citations) != sorted(set(self.citations)):
            raise FactInvalid(self.id, "citation ids are not sorted and unique")
        if list(self.rests_on) != sorted(set(self.rests_on)):
            raise FactInvalid(self.id, "rests_on is not sorted and unique")
        derived = self.kind in rules.RULE_DERIVED
        if derived and not self.rests_on:
            raise FactInvalid(self.id, "a derived fact rests on nothing")
        if not derived and self.kind not in RESTING and self.rests_on:
            raise FactInvalid(self.id, "only a derived fact, a count or a question rests on facts")
        expected = expected_id(self.value)
        if expected is not None and expected != self.id:
            raise FactInvalid(self.id, "the id is not built from the value")
        return self


class FactSet(BaseModel):
    model_config = TOOL_CONFIG

    format: Literal["memo-facts-v1", "memo-facts-v2"] = "memo-facts-v1"
    facts: Annotated[tuple[Fact, ...], Field(min_length=1)]
    citations: dict[CitationId, FactCitation]
    quotes: dict[FactId, FlagQuote] = Field(default_factory=dict)

    @model_serializer(mode="wrap")
    def _leave_out_an_empty_quote_table(
        self, handler: SerializerFunctionWrapHandler
    ) -> dict[str, object]:
        """No quotes, no quote table, so a set with none is byte for byte what it was before
        the table existed (D69's precedent)."""
        data: dict[str, object] = handler(self)
        return {key: item for key, item in data.items() if key != "quotes" or self.quotes}

    @model_validator(mode="after")
    def _the_set_holds_together(self) -> FactSet:
        if self.format == "memo-facts-v1":
            self._check_v1_shape()
        ids = [fact.id for fact in self.facts]
        if ids != sorted(set(ids)):
            raise FactInvalid(ids[0], "fact ids are not unique and sorted")
        if sorted(fact.order for fact in self.facts) != list(range(len(ids))):
            raise FactInvalid(ids[0], "the reading order is not 0 to n-1 once each")
        if list(self.citations) != sorted(self.citations):
            raise FactInvalid(ids[0], "the citation table is not sorted")
        for key, cite in self.citations.items():
            if key != citation_id(cite):
                raise FactInvalid(key, "a citation is filed under another id")
        by_id = {fact.id: fact for fact in self.facts}
        for fact in self.facts:
            self._check_fact(fact, by_id)
        self._check_tiers_of_rule_facts()
        unused = sorted(set(self.citations) - {c for f in self.facts for c in f.citations})
        if unused:
            raise FactInvalid(unused[0], "a table citation that no fact cites")
        if self.format == "memo-facts-v2":
            check_v2(self.facts, self.quotes, self.citations)
        return self

    def _check_v1_shape(self) -> None:
        """A memo-facts-v1 set holds v1's fifteen kinds only, no older mark, no count of flags
        and no quote (D88), so what it stores is v1's shape, byte for byte."""
        if self.quotes:
            raise FactInvalid(next(iter(self.quotes)), V1_REFUSED)
        v1_kinds = get_args(FactKind)[:V1_KINDS]
        for fact in self.facts:
            value = fact.value
            if (
                fact.kind not in v1_kinds
                or (isinstance(value, FigureValue) and value.older is not None)
                or (isinstance(value, CountValue) and value.name.startswith(FLAG_COUNTS))
            ):
                raise FactInvalid(fact.id, V1_REFUSED)

    def _check_tiers_of_rule_facts(self) -> None:
        standards = [
            f.value
            for f in self.facts
            if isinstance(f.value, ConditionValue) and f.value.level == "standard"
        ]
        for fact in self.facts:
            value = fact.value
            if isinstance(value, FindingValue | NotMeasuredValue) and any(
                s.standard_id == value.standard_id and s.tier != value.tier for s in standards
            ):
                raise FactInvalid(fact.id, "its tier is not the tier of its standard")

    def _check_fact(self, fact: Fact, by_id: dict[str, Fact]) -> None:
        if any(cite not in self.citations for cite in fact.citations):
            raise FactInvalid(fact.id, "a citation id is not in the table")
        resting = [by_id.get(other) for other in fact.rests_on]
        if any(other is None for other in resting):
            raise FactInvalid(fact.id, "it rests on a fact that does not exist")
        known = [other for other in resting if other is not None]
        if fact.kind in rules.RULE_DERIVED and any(o.kind not in rules.RULE_KINDS for o in known):
            raise FactInvalid(fact.id, "a derived fact rests on something but rule facts")
        if known and set(fact.citations) != {c for o in known for c in o.citations}:
            raise FactInvalid(fact.id, "its citations are not the union of those it rests on")
        rules.check_tier(fact.id, fact.value, [other.value for other in known])
        rules.check_citations(
            fact.id, fact.kind, fact.value, [self.citations[cite] for cite in fact.citations]
        )
        if isinstance(fact.value, CountValue):
            self._check_count(fact, fact.value, by_id)
        if isinstance(fact.value, FindingValue) and fact.value.figure is not None:
            figure = by_id.get(fact.value.figure)
            xbrl = {c for c in fact.citations if self.citations[c].kind == "xbrl"}
            if figure is None or figure.kind != "figure" or not xbrl <= set(figure.citations):
                raise FactInvalid(fact.id, "a finding's figure is not the figure it cites")

    def _check_count(self, fact: Fact, value: CountValue, by_id: dict[str, Fact]) -> None:
        counted = counts.counted_by_facts(value.name)
        if counted and value.count != len(fact.rests_on):
            raise FactInvalid(fact.id, "a count differs from the facts it counts")
        if not counted and fact.rests_on:
            raise FactInvalid(fact.id, "this count counts no facts")
        member = counts.members_of(value.name)
        if not all(member(by_id[other]) for other in fact.rests_on):
            raise FactInvalid(fact.id, "a count rests on a fact outside its population")
        if value.form_type is not None:
            if slug(value.form_type) != value.name.removeprefix("filings.form."):
                raise FactInvalid(fact.id, "a form count's form_type does not match its name")
            for other in fact.rests_on:
                filing = by_id[other].value
                if not isinstance(filing, FilingValue) or filing.form_type != value.form_type:
                    raise FactInvalid(
                        fact.id, "a form count's form_type differs from a filing it counts"
                    )
        if not fact.rests_on:
            population = counts.population_citations(value.name, self.facts, self.citations)
            if not population:
                raise FactInvalid(fact.id, "the population of this count is empty")
            if set(fact.citations) != population:
                raise FactInvalid(fact.id, "a count that counts nothing must cite its population")
