"""An article's language by its outlet, read from the site's address alone, the same in Python and on the desk page."""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from src.shared.outlets import lang_of

ROOT = Path(__file__).resolve().parents[1]
# A story's path can name another paper; only the site says which paper it is.
LINKS = {
    "https://www.beritaharian.sg/singapura/ang-yiting-dilantik-editor-baru-lianhe-zaobao-mulai-mei": "ms",
    "https://www.straitstimes.com/singapore/zaobao-digital-special-on-inequality-wins-award": "en",
    "https://www.straitstimes.com/singapore/tamil-murasu-at-100": "en",
    "https://www.tamilmurasu.com.sg/singapore/berita-harian-and-zaobao-share-a-stage": "ta",
    "https://www.zaobao.com.sg/news/singapore/story20220912-1312003": "zh",
    "https://www.zaobao.com/news/singapore/story1": "zh",
    "HTTPS://WWW.BERITAHARIAN.SG/singapura/x": "ms",
    "": "en",
}


def test_the_language_is_the_sites_not_a_word_in_the_path():
    assert {link: lang_of(link) for link in LINKS} == LINKS
    assert lang_of(None) == "en"


def test_a_names_language_follows_its_articles_site():
    from src.export.cards import name_language
    tamil = "https://www.tamilmurasu.com.sg/singapore/lianhe-zaobao-editor-visits"
    assert name_language("ஆங் யிட்டிங்", "Ang Yiting", tamil) == "TAM"          # once taken for a Chinese article
    assert name_language("Ang Yiting", "Ang Yiting", "https://www.straitstimes.com/singapore/zaobao-editor") == ""


def test_the_notices_count_a_card_in_its_articles_language():
    from src.export.notify import languages_of
    card = {"sources": [{"link": next(iter(LINKS))}, {"link": "https://www.zaobao.com.sg/news/x"}]}
    assert languages_of(card) == {"ms", "zh"}


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("page", ["src/export/desk_template.html", "prototype/desk.template.html"])
def test_the_desk_page_reads_it_as_python_does(page):
    text = (ROOT / page).read_text(encoding="utf-8")
    code = "\n".join(re.search(rf"^const {name} = .*$", text, re.M).group(0) for name in ("hostOf", "langOf"))
    script = code + f"\nconsole.log(JSON.stringify({json.dumps(list(LINKS))}.map(langOf)));"
    out = subprocess.run(["node", "-e", script], capture_output=True, text=True, timeout=60, check=True).stdout
    assert dict(zip(LINKS, json.loads(out))) == LINKS
