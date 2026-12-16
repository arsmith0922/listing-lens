from __future__ import annotations

from listinglens.memo.render_fill import render_memo
from listinglens.memo.render_fill_v2 import render_memo_v2
from listinglens.memo.render_page import page_html
from listinglens.memo.render_page_head import RecordStamp, page_header
from listinglens.memo.render_page_v2 import page_html_v2
from listinglens.memo.render_text import to_text
from listinglens.memo.render_text_v2 import to_text_v2
from listinglens.workflow.record import MemoRecord, provenance
from listinglens.workflow.record_v2 import MemoRecordV2

# The page and the plain text of a memo record (D73, D88): the record's narrative rendered over its
# fact set by its own format's renderer (which runs the checker again), with its provenance, the
# header from its context and facts, and its stamp. A record is validated when it is built or
# loaded (D72), so a page is only ever made from one that holds together. Nothing here reads a
# clock, writes a file or prints.


def memo_page(record: MemoRecord | MemoRecordV2) -> str:
    """The HTML page of a memo record: the same record always gives the same bytes."""
    header = page_header(record.run_context, record.fact_set)
    stamp = RecordStamp(
        format=record.format,
        created_at=record.created_at,
        fact_set_digest=record.fact_set_digest,
    )
    if isinstance(record, MemoRecordV2):
        memo = render_memo_v2(record.narrative, record.fact_set)
        return page_html_v2(memo, provenance(record), header, stamp)
    return page_html(
        render_memo(record.narrative, record.fact_set), provenance(record), header, stamp
    )


def memo_text(record: MemoRecord | MemoRecordV2) -> str:
    """The plain text of a memo record, by its own format's projection."""
    if isinstance(record, MemoRecordV2):
        return to_text_v2(render_memo_v2(record.narrative, record.fact_set))
    return to_text(render_memo(record.narrative, record.fact_set))
