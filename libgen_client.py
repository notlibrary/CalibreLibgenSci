#!/usr/bin/env python3
import re
from dataclasses import dataclass
from urllib.error import URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import Request, urlopen

from lxml import html
from lxml.etree import ParserError

MIRRORS = ('https://libgen.li/', 'https://libgen.vg/', 'https://libgen.la/')
RESULTS_PER_PAGE = 25
MD5 = re.compile(r'[0-9a-f]{32}', re.IGNORECASE)


def fetch_page(url, timeout):
    request = Request(url, headers={'User-Agent': 'Mozilla/5.0'})
    with urlopen(request, timeout=timeout) as response:
        return html.fromstring(response.read()), response.geturl()


@dataclass
class LibgenBook:
    title: str
    authors: str
    language: str
    size: str
    file_extension: str
    md5: str
    poffset: int


def parse_books(table, poffset):
    for row in table.xpath('.//tr'):
        cells = row.xpath('./td')
        if len(cells) < 9:
            continue

        titles = cells[0].xpath(
            './/a[contains(@href, "edition.php?id=") and not(.//font) and not(i[normalize-space(.) = normalize-space(..)])]'
        )
        if not titles:
            continue
        title = titles[0].text_content().strip()
        extension = cells[7].text_content().strip().upper()
        if not title or not re.fullmatch(r'[A-Z0-9]+', extension):
            continue

        for href in cells[8].xpath('.//a/@href'):
            link = urlsplit(href)
            if link.path.rsplit('/', 1)[-1] not in ('ads.php', 'get.php'):
                continue
            digest = parse_qs(link.query).get('md5', [''])[0]
            if MD5.fullmatch(digest):
                yield LibgenBook(
                    title, cells[1].text_content().strip() or 'Unknown',
                    cells[4].text_content().strip(), cells[6].text_content().strip(),
                    extension, digest.lower(), poffset,
                )
                break


class LibgenNonFictionClient:
    def __init__(self, mirror=None):
        self.base_url = 'https://{}/'.format(mirror) if mirror else MIRRORS[0]
        self.mirrors = tuple(dict.fromkeys((self.base_url,) + MIRRORS))

    def search(self, query, max_results, timeout=10):
        if isinstance(query, bytes):
            query = query.decode('utf-8')
        query = query.strip()
        suffix = re.search(r'\s+p([0-9]+)$', query)
        poffset = 0
        if suffix:
            poffset = int(suffix[1])
            query = query[:suffix.start()]
        if not query or max_results <= 0:
            return []

        books = []
        seen = set()
        request_timeout = min(timeout, 8) if timeout and timeout > 0 else 8
        for page in range(poffset + 1, poffset + 1 + (max_results + RESULTS_PER_PAGE - 1) // RESULTS_PER_PAGE):
            params = urlencode({
                'req': query, 'res': RESULTS_PER_PAGE, 'topics[]': 'l',
                'curtab': 'f', 'page': page,
            })
            for mirror in self.mirrors:
                try:
                    tree, _ = fetch_page(mirror + 'index.php?' + params, request_timeout)
                except (URLError, OSError, ParserError):
                    continue
                tables = tree.xpath('//table[@id="tablelibgen"]')
                if tables:
                    page_books = list(parse_books(tables[0], poffset))
                    break
                if tree.xpath('//a[contains(@href, "curtab=f")]/span[normalize-space(.)="0"]'):
                    return books
            else:
                break

            for book in page_books:
                if book.md5 not in seen:
                    seen.add(book.md5)
                    books.append(book)
            if not page_books or len(books) >= max_results:
                break
        return books[:max_results]

    def get_detail_url(self, md5):
        return self.base_url + 'ads.php?' + urlencode({'md5': md5})

    def get_download_url(self, md5, timeout=10):
        if not MD5.fullmatch(md5):
            return None

        request_timeout = min(timeout, 8) if timeout and timeout > 0 else 8
        for mirror in self.mirrors:
            landing = mirror + 'ads.php?' + urlencode({'md5': md5})
            try:
                tree, response_url = fetch_page(landing, request_timeout)
            except (URLError, OSError, ParserError):
                continue

            response = urlsplit(response_url)
            for href in tree.xpath('//a[contains(@href, "get.php?")]/@href'):
                download = urljoin(response_url, href)
                link = urlsplit(download)
                params = parse_qs(link.query)
                if (
                    link.scheme == 'https'
                    and link.netloc == response.netloc
                    and link.path == '/get.php'
                    and params.get('md5', [''])[0].lower() == md5.lower()
                    and params.get('key')
                ):
                    return download
        return None
