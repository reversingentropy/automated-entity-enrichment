"""
The week's approved changes, as the Excel file the reviewers work from.

    python -m src.export --weekly                     # the last seven days
    python -m src.export --weekly --since 2026-09-21  # from a date

Agreed with the reviewers, 28 Sep 2026: one file a week, two sheets (existing
entities and new ones), one row per change, and a Status column each reviewer
sets to Done once the change is in TTE. Each reviewer applies their own
changes by hand, so rows are grouped by reviewer. Test accounts are left out.
"""

import datetime as dt
import re
from pathlib import Path

from src.shared.names import DELIMITER

HEADERS = ["UID", "Descriptor", "Key Vocabulary", "Attribute", "Current Value",
           "Suggested Value", "Article URL", "Reviewer", "Timestamp", "Status"]
SGT = dt.timezone(dt.timedelta(hours=8))
# Several articles behind one change go in its Article URL cell, one per line.
DELIMITER_LINE = "\n"

# The desk's own test: a name in Chinese, Malay-Jawi or Tamil script.
_NON_LATIN = re.compile(r"[^\x00-\x7FÀ-ɏ\s.,'’()\-]")

# TTE's English vocabularies: the type each holds, and the languages it has a version
# in (the 1 Sep 2026 dump). A language version holds only a name, linked to the English
# record, so a name in another language is TTE's link from the English record (ENGtoCHI,
# ENGtoTAM, ENGtoMAY), and only where TTE keeps that language: never for a programme, a
# legal act or a historical event. The desk holds the same (VOCABS in the page).
VOCABS = {"_People": ("PERSON", "CHI TAM"), "_Organisations": ("ORGANISATION", "CHI MAY TAM"),
          "_GeoBuildings": ("FACILITY", "CHI MAY TAM"), "_Geographics": ("LOCATION", "CHI MAY TAM"),
          "_Events": ("EVENT", "CHI MAY TAM"), "_Historical_Events": ("EVENT", ""),
          "_Awards": ("AWARD", "CHI MAY TAM"), "_Programmes": ("PROGRAMME", ""), "_LegalActs": ("LEGAL_ACT", "")}
_CJK = re.compile(r"[\u3400-\u9fff]")
_TAMIL = re.compile(r"[\u0B80-\u0BFF]")


def vocab_for(entity_type: str) -> str:
    """The English vocabulary a new record of this type goes into (an event: _Events)."""
    return next((v for v, (t, _) in VOCABS.items() if t == entity_type), "")


def eng_to(name: str) -> str:
    """TTE's link to a name in another language. Any the desk asks about that is neither Chinese nor Tamil is Malay."""
    return "ENGto" + ("CHI" if _CJK.search(name) else "TAM" if _TAMIL.search(name) else "MAY")


def _day(stamp: str) -> str:
    """An ISO time as the Singapore date, written 28/9/2026."""
    when = dt.datetime.fromisoformat(stamp.replace("Z", "+00:00")).astimezone(SGT)
    return f"{when.day}/{when.month}/{when.year}"


def rows_for(decisions: list[dict], cards: dict[str, dict], vocab_of: dict[str, str]) -> tuple[list[list], list[list]]:
    """
    Existing-entity rows and new-entity rows, one per change.

    `decisions` are the desk's labels (one per proposal); `cards` maps each
    proposal id to its card; `vocab_of` maps a record's UID to its TTE
    vocabulary. A card settled several proposals with one decision, so each
    decision is taken once per card, and a change repeated by two articles is
    one row.
    """
    existing, new, seen_cards, seen_rows = [], [], set(), set()
    for d in sorted(decisions, key=lambda d: d.get("at") or ""):
        card = cards.get(str(d.get("pid")))
        if d.get("verdict") != "approve" or not card or card["key"] in seen_cards:
            continue
        seen_cards.add(card["key"])
        who, when = d.get("reviewer", ""), _day(d["at"])
        # Marked on the desk once the change is made in TTE.
        status = "Done" if d.get("done") else ""
        src = (card.get("sources") or [{}])[0]
        # A new record is built from every article on its card: each one, the one on screen first, one per line.
        every = DELIMITER_LINE.join(dict.fromkeys(l for l in [d.get("link")] + [s.get("link") for s in card.get("sources") or []] if l))

        def add(sheet, uid, name, vocab, attr, current, proposed, link):
            key = (uid or name, attr, proposed)
            if key not in seen_rows:
                seen_rows.add(key)
                sheet.append([uid, name, vocab, attr, current, proposed, link or every or src.get("link", ""), who, when, status])

        if d.get("chose") == "new-entity":
            # The record under its English name, as the reviewer left it; a decision from before the desk saved
            # the names has the model's. A name the article gives in another language is TTE's link from it.
            names = d.get("names") or {}
            name = names.get("name") or card.get("entityEn") or card["entity"]
            other = card.get("entityEn") and card["entityEn"] != card["entity"]
            variant = names["variant"] if "variant" in names else card["entity"] if other else ""
            # The Key Vocabulary the reviewer chose on the desk; before the desk saved it, the type's.
            vocab = d.get("vocab") or vocab_for(d.get("ctype") or card.get("type", ""))
            # The fields as the reviewer left them on the desk: edited, and without any left out with ×.
            # A decision from before the desk saved them names only what was left out.
            fields = d.get("fields")
            if fields is None:
                out = {(o.get("field"), o.get("value")) for o in d.get("leftOut") or []}
                fields = []
                for f in card.get("newsFields") or []:
                    kept = [v for v in str(f.get("value") or "").split(DELIMITER) if v.strip() and (f["key"], v) not in out]
                    if kept:
                        fields.append({"key": f["key"], "value": DELIMITER.join(kept)})
            # A name TTE already holds was given a Qualifier on the desk; TTE's descriptor carries it, "Elangovan (Writer)".
            qualifier = next((f["value"] for f in fields if f["key"] == "Qualifier"), "")
            if qualifier:
                name = f"{name} ({qualifier})"
            for f in fields:
                add(new, "", name, vocab, f["key"], "", f["value"], None)
            link = eng_to(variant) if variant else ""
            if link and link[5:] in VOCABS.get(vocab, ("", ""))[1].split():
                add(new, "", name, vocab, link, "", variant, None)
            if not fields:
                add(new, "", name, vocab, "Name", "", name, None)
            continue

        uid, record = d.get("chose") or "", d.get("record") or ""
        vocab = vocab_of.get(uid, "")
        # Only what the reviewer accepted. A name in another language TTE lacks is asked
        # on the desk as a change like any other, so it is here when accepted, as edited,
        # as TTE's link from the English record.
        for r in d.get("rows") or []:
            attr = eng_to(r.get("proposed", "")) if r["field"] == "Non-English name" else r["field"]
            add(existing, uid, record, vocab, attr, r.get("current", ""), r.get("proposed", ""), r.get("from"))

    order = lambda row: (row[7], row[1], row[3])
    return sorted(existing, key=order), sorted(new, key=order)


WIDTHS = {"UID": 12, "Descriptor": 32, "Key Vocabulary": 18, "Attribute": 24, "Current Value": 40,
          "Suggested Value": 40, "Article URL": 50, "Article Date": 12, "Reviewer": 16, "Timestamp": 12,
          "Status": 10}


def write(existing: list[list], new: list[list], path: Path, headers: list[str] = HEADERS) -> Path:
    """
    The two sheets, headers bold, columns sized, Status (the last column) a
    Done/blank list. A date value is written as a real date, so Excel sorts
    and filters it as one.
    """
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font
    from openpyxl.utils import get_column_letter
    from openpyxl.worksheet.datavalidation import DataValidation

    wb = Workbook()
    status = get_column_letter(len(headers))
    for i, (title, rows) in enumerate((("Existing entities", existing), ("New entities", new))):
        ws = wb.active if i == 0 else wb.create_sheet()
        ws.title = title
        ws.append(headers)
        for cell in ws[1]:
            cell.font = Font(bold=True)
        for r, row in enumerate(rows, start=2):
            ws.append(row)
            for c, value in enumerate(row, start=1):
                if isinstance(value, dt.date):
                    ws.cell(row=r, column=c).number_format = "d/m/yyyy"
                elif isinstance(value, str) and "\n" in value:
                    ws.cell(row=r, column=c).alignment = Alignment(wrap_text=True, vertical="top")
        ws.freeze_panes = "A2"
        for n, name in enumerate(headers, start=1):
            ws.column_dimensions[get_column_letter(n)].width = WIDTHS.get(name, 16)
        done = DataValidation(type="list", formula1='"Done"', allow_blank=True)
        ws.add_data_validation(done)
        done.add(f"{status}2:{status}{max(len(rows) + 1, 2) + 200}")
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)
    return path


def build(since: dt.date, out: Path | None = None) -> tuple[Path, int, int]:
    """Read the week's decisions and the deck, and write the file."""
    from src.export.reviews import from_table
    from src.shared.pagination import fetch_all
    from src.shared.supabase_client import get_client

    client = get_client()
    start = dt.datetime.combine(since, dt.time(), SGT)
    decisions = [doc for doc, _ in from_table()
                 if dt.datetime.fromisoformat(doc["at"].replace("Z", "+00:00")) >= start]
    cards = {}
    for r in fetch_all(lambda: client.from_("deck").select("key, card"), order="key"):
        for pid in r["card"].get("pids") or []:
            cards[str(pid)] = r["card"]
    uids = sorted({d.get("chose") for d in decisions if d.get("chose") not in (None, "", "new-entity")})
    vocab_of = {}
    for i in range(0, len(uids), 200):
        for e in client.from_("entities").select("uid, vocabulary").in_("uid", uids[i:i + 200]).execute().data:
            vocab_of[e["uid"]] = e["vocabulary"]
    existing, new = rows_for(decisions, cards, vocab_of)
    today = dt.datetime.now(SGT).date()
    out = out or Path("data/changes") / f"approved-changes-{today.isoformat()}.xlsx"
    return write(existing, new, out), len(existing), len(new)
