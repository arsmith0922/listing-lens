from __future__ import annotations

import json


def hit(
    n: int,
    *,
    description: str | None = "10-K",
    adsh: str | None = None,
    name: str = "doc.htm",
    form: str = "10-K",
    file_type: str = "10-K",
    file_date: str = "2023-11-03",
    cik: str = "0000320193",
    hit_id: str | None = None,
) -> dict[str, object]:
    """A synthetic EFTS hit with a distinct, valid accession number per n unless one is given; its
    _id is accession:name, as EFTS writes it, unless one is given."""
    accession = adsh or f"0000320193-23-{n:06d}"
    source: dict[str, object] = {
        "adsh": accession,
        "ciks": [cik],
        "display_names": ["Apple Inc."],
        "form": form,
        "root_forms": [form],
        "file_date": file_date,
        "period_ending": "2023-09-30",
        "file_type": file_type,
        "file_description": description,
        "file_num": ["001-36743"],
        "film_num": ["231373000"],
        "biz_states": ["CA"],
        "biz_locations": ["Cupertino, CA"],
        "inc_states": ["CA"],
        "sics": ["3571"],
        "items": [],
        "sequence": 1,
        "xsl": None,
    }
    return {"_id": hit_id or f"{accession}:{name}", "_source": source}


def page(hits: list[dict[str, object]], *, total: int = 0, relation: str = "eq") -> bytes:
    """A synthetic EFTS response body in the real envelope shape."""
    body = {
        "took": 1,
        "hits": {"total": {"value": total, "relation": relation}, "hits": hits},
        "aggregations": {},
    }
    return json.dumps(body).encode()
