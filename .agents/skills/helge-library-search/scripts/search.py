#!/usr/bin/env python3
"""Search the public HelGe catalogue and retrieve live branch holdings."""

import argparse
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from html import unescape
from html.parser import HTMLParser
from http.cookiejar import CookieJar
import json
import re
import sys
import time
import unicodedata
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, Request, build_opener
import xml.etree.ElementTree as ET

ORIGIN = "https://www.helgebiblioteken.se"
GAVLE_CENTRAL = {"agnes", "agnes kulturhus", "gavle stadsbibliotek", "gavle bibliotek"}
# Public advanced-search branch identifier, not a Wicket session index.
GAVLE_BRANCH = r"ASE100126\|afaa36aa\-df9a\-4cb9\-9c4a\-e860c5efef30\|8e3d68bd\-9d22\-429a\-a34c\-4e20cdf0be28"
REQUEST_INTERVAL = 10.5
VOID_TAGS = set("area base br col embed hr img input link meta param source track wbr".split())
CALLBACK = re.compile(r"wicketAjaxGet\('([^']+)'")


class CatalogueError(Exception):
    pass


class HTMLTree(HTMLParser):
    def __init__(self, source):
        super().__init__(convert_charrefs=True)
        self.root = ET.Element("document")
        self.stack = [self.root]
        self.feed(source)

    def handle_starttag(self, tag, attrs):
        node = ET.SubElement(self.stack[-1], tag, {k: v or "" for k, v in attrs})
        if tag not in VOID_TAGS:
            self.stack.append(node)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in VOID_TAGS:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        for index in range(len(self.stack) - 1, 0, -1):
            if self.stack[index].tag == tag:
                del self.stack[index:]
                break

    def handle_data(self, data):
        node = self.stack[-1]
        if len(node):
            node[-1].tail = (node[-1].tail or "") + data
        else:
            node.text = (node.text or "") + data


def text(node):
    return " ".join("".join(node.itertext()).split()) if node is not None else ""


def by_class(root, name):
    return [node for node in root.iter() if name in node.get("class", "").split()]


def field(root, name):
    nodes = by_class(root, name)
    if not nodes:
        return ""
    values = by_class(nodes[0], "arena-value")
    return text(values[0] if values else nodes[0])


def normalize(value):
    return "".join(c for c in unicodedata.normalize("NFKD", value.casefold())
                   if not unicodedata.combining(c))


def library_matches(name, requested):
    needle = normalize(requested).strip()
    if needle in GAVLE_CENTRAL:
        return normalize(name) == "gavle stadsbibliotek"
    return needle in normalize(name)


def search_query(title, author):
    clauses = []
    for value, indexes in ((author, ("author_index", "contributor_index")),
                           (title, ("title_index", "titleMain_index"))):
        if value:
            terms = []
            for token in value.split():
                escaped = re.sub(r'([+\-!(){}\[\]^"~*?:\\/&|])', r"\\\1", token)
                terms.append(f"({indexes[0]}:{escaped} OR {indexes[1]}:{escaped})")
            clauses.append("(" + " AND ".join(terms) + ")")
    return " AND ".join(clauses)


def search_url(title, author, library=None):
    query = search_query(title, author)
    if library and normalize(library) in GAVLE_CENTRAL:
        query = f"branchId_index:{GAVLE_BRANCH} AND {query}"
    return ORIGIN + "/search?" + urlencode({
        "p_p_id": "searchResult_WAR_arenaportlet",
        "p_p_lifecycle": "1",
        "p_p_state": "normal",
        "p_r_p_arena_urn:arena_search_query": query,
        "p_r_p_arena_urn:arena_search_type": "solr",
        "p_r_p_arena_urn:arena_sort_advice": "field=Relevance&direction=Descending",
    })


def edition(record, prefix, url):
    record_id = field(record, "arena-record-id")
    title = field(record, prefix + "title")
    if not title or not record_id or not url:
        raise CatalogueError("Catalogue record is missing its title, URL or ID.")
    return {
        "record_id": record_id, "title": title,
        "author": field(record, prefix + "author"),
        "year": field(record, prefix + "year"),
        "language": field(record, prefix + "language"),
        "media": field(record, prefix + "media"),
        "url": urljoin(ORIGIN, url),
    }


def parse_search(source):
    root = HTMLTree(source).root
    records = []
    for record in by_class(root, "arena-record"):
        titles = by_class(record, "arena-record-title")
        links = list(titles[0].iter("a")) if titles else []
        records.append(edition(record, "arena-record-", links[0].get("href") if links else None))
    feedback = " ".join(text(n) for n in by_class(root, "feedbackPanelINFO"))
    match = re.search(r"gav\s+([\d\s]+)\s+tr[äa]ff(?:ar)?\b", feedback)
    if not match:
        raise CatalogueError("Cannot identify search result count; catalogue markup may have changed.")
    total = int("".join(match[1].split()))
    if total and not records:
        raise CatalogueError("Catalogue reports matches but no records could be parsed.")
    return records, total


def ajax_fragment(source):
    try:
        root = ET.fromstring(source)
    except ET.ParseError as exc:
        raise CatalogueError("Expected a Wicket XML availability response.") from exc
    if root.tag != "ajax-response" or root.find("redirect") is not None:
        raise CatalogueError("Availability session expired or returned an unexpected response.")
    components = root.findall("component")
    if not components:
        raise CatalogueError("Availability response contains no components.")
    return HTMLTree("\n".join(node.text or "" for node in components)).root


def callback_url(node):
    match = CALLBACK.search(node.get("onclick", ""))
    if not match:
        raise CatalogueError("Holding is missing its Wicket GET callback.")
    return unescape(match[1])


def holding_links(root):
    holdings = []
    for container in by_class(root, "arena-holding-container"):
        links = [a for a in container.iter("a")
                 if a.get("aria-label", "").startswith("Välj för att visa tillgänglighet på ")]
        if links:
            statuses = by_class(container, "arena-availability-right")
            holdings.append((links[0], text(statuses[0]) if statuses else ""))
    return holdings


def availability(status):
    normalized = normalize(status)
    if normalized == "inne":
        return True
    if normalized == "inte inne":
        return False
    return None


def copy_details(root):
    contents = text(root)
    counts = {}
    for key, label in (("total", "Totalt"), ("available", "Inne")):
        values = re.findall(rf"\b{label}:\s*(\d+)", contents)
        if values:
            counts[key] = sum(map(int, values))
    return {"counts": counts, "details": contents}


class Client:
    def __init__(self):
        self.opener = build_opener(HTTPCookieProcessor(CookieJar()))
        self.last_request = None

    def get(self, url, ajax=False):
        if urlsplit(url).scheme != "https" or urlsplit(url).netloc != urlsplit(ORIGIN).netloc:
            raise CatalogueError("Refusing a catalogue request outside the HelGe HTTPS origin.")
        headers = {"User-Agent": "helge-library-search/1.0", "Accept-Language": "sv-SE"}
        if ajax:
            headers["Wicket-Ajax"] = "true"
        for attempt in range(3):
            if self.last_request is not None:
                time.sleep(max(0, REQUEST_INTERVAL - (time.monotonic() - self.last_request)))
            self.last_request = time.monotonic()
            try:
                with self.opener.open(Request(url, headers=headers), timeout=30) as response:
                    if urlsplit(response.url).netloc != urlsplit(ORIGIN).netloc:
                        raise CatalogueError("Catalogue redirected outside the HelGe origin.")
                    return response.read().decode("utf-8")
            except HTTPError as exc:
                if exc.code != 429 or attempt == 2:
                    raise
                retry = exc.headers.get("Retry-After", "30")
                try:
                    delay = int(retry) if retry.isdigit() else (
                        parsedate_to_datetime(retry) - datetime.now(timezone.utc)).total_seconds()
                except (TypeError, ValueError) as error:
                    raise CatalogueError("Invalid Retry-After header from catalogue.") from error
                exc.close()
                if delay > 60:
                    raise CatalogueError("Catalogue is rate limited; retry later.")
                delay = max(1, delay)
                print(f"Catalogue rate limited; retrying in {delay:g}s.", file=sys.stderr)
                time.sleep(delay)
        raise CatalogueError("Catalogue request exhausted retries.")

    def expand(self, node):
        return ajax_fragment(self.get(callback_url(node), ajax=True))

    def holdings(self, record_url, city, library, source=None):
        if source is None:
            source = self.get(record_url)
        root = HTMLTree(source).root
        if not holding_links(root):
            urls = [unescape(match[1]) for match in CALLBACK.finditer(source)]
            urls = [url for url in urls if re.search(
                r":recordPanel:holdingsPanel::IBehaviorListener:",
                parse_qs(urlsplit(url).query).get("p_p_resource_id", [""])[0])]
            if len(urls) != 1:
                raise CatalogueError("Cannot identify the initial holdings callback.")
            root = ajax_fragment(self.get(urls[0], ajax=True))
        organizations = holding_links(root)
        if not organizations and not re.search(r"(?i)inga exemplar|saknar bestånd", text(root)):
            raise CatalogueError("No holdings or explicit no-holdings message found.")
        results = []
        for organization, _ in organizations:
            municipality = re.sub(r"\s+folkbibliotek$", "", text(organization)).strip()
            if city and normalize(city) != normalize(municipality):
                continue
            branches = holding_links(self.expand(organization))
            if not branches:
                raise CatalogueError(f"No branches found for {municipality}.")
            for branch, status in branches:
                name = text(branch)
                if library and not library_matches(name, library):
                    continue
                details_root = self.expand(branch)
                details = copy_details(details_root)
                if not details["counts"]:
                    raise CatalogueError(f"No copy counts found for {name}.")
                results.append({"city": municipality, "library": name,
                                "status": status, "available": availability(status), **details})
        return results


def run(args, client):
    url = search_url(args.title, args.author, args.library)
    source = client.get(url)
    redirect = re.search(r"location\.replace\('(" + re.escape(ORIGIN) + r"/results\?[^']+)'\)", source)
    detail = None
    if redirect:
        record_url = unescape(redirect[1])
        detail = client.get(record_url)
        panels = by_class(HTMLTree(detail).root, "arena-catalogue-detail")
        if len(panels) != 1:
            raise CatalogueError("Expected one catalogue detail after search redirect.")
        records, total = [edition(panels[0], "arena-detail-", record_url)], 1
    else:
        records, total = parse_search(source)
    selected = records[:args.limit]
    if not args.catalogue_only:
        city = args.city
        if not city and args.library and normalize(args.library) in GAVLE_CENTRAL:
            city = "Gävle"
        for record in selected:
            record["holdings"] = client.holdings(record["url"], city, args.library, detail)
            if args.available:
                record["holdings"] = [h for h in record["holdings"] if h["available"] is True]
    if args.city or args.library or args.available:
        selected = [record for record in selected if record["holdings"]]
    return {
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "availability_checked": not args.catalogue_only,
        "query": {"title": args.title, "author": args.author, "city": args.city,
                  "library": args.library, "available_only": args.available},
        "search_url": url, "total_catalogue_matches": total,
        "records_checked": min(len(records), args.limit),
        "truncated": total > min(len(records), args.limit),
        "books": selected,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--title", help="One or more title words, e.g. 'liftarens guide'")
    parser.add_argument("--author", help="Full or partial author name")
    parser.add_argument("--catalogue-only", action="store_true",
                        help="List matching editions without checking availability")
    parser.add_argument("--city", help="Exact catalogue municipality, e.g. Gävle")
    parser.add_argument("--library", help="Branch substring or Agnes kulturhus")
    parser.add_argument("--available", action="store_true", help="Only branches marked Inne")
    parser.add_argument("--limit", type=int, default=10, help="Maximum records to inspect (1-50)")
    args = parser.parse_args()
    for name in ("title", "author", "city", "library"):
        value = getattr(args, name)
        if value is not None:
            if not value.strip():
                parser.error(f"--{name} must not be blank")
            setattr(args, name, value.strip())
    if not args.title and not args.author:
        parser.error("provide --title and/or --author")
    if args.catalogue_only and (args.city or args.library or args.available):
        parser.error("--catalogue-only cannot be combined with --city, --library or --available")
    if not 1 <= args.limit <= 50:
        parser.error("--limit must be between 1 and 50")
    try:
        result = run(args, Client())
    except (CatalogueError, URLError, TimeoutError, UnicodeDecodeError) as exc:
        print(f"Library search failed: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
