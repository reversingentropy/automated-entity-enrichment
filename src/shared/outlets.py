"""
An article's language, by its outlet, read from its link's site address alone.

Searching the whole link went wrong whenever a story's path named another paper: a Berita Harian story about
Lianhe Zaobao's editor has "zaobao" in its path, and was taken for Chinese. The desk page (langOf) and the
database (link_lang in sql/15_desk_queue.sql) read it the same way.
"""

from urllib.parse import urlparse


def host_of(link: str | None) -> str:
    """The site's address, in lower case; the link itself when it has no scheme to find one by."""
    link = link or ""
    return (urlparse(link).netloc or link).lower()


def lang_of(link: str | None) -> str:
    """zh, ms, ta or en, by the outlet: Lianhe Zaobao, Berita Harian, Tamil Murasu, or any other."""
    host = host_of(link)
    return "zh" if "zaobao" in host else "ms" if "beritaharian" in host else "ta" if "tamilmurasu" in host else "en"
