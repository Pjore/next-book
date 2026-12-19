import argparse
from email.message import Message
from io import StringIO
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError
from urllib.parse import unquote_plus

from search import (
    CatalogueError, Client, HTMLTree, ajax_fragment, availability, callback_url,
    copy_details, holding_links, library_matches, parse_search, run, search_query,
)


def ajax(html):
    return f"<ajax-response><component id='holding'><![CDATA[{html}]]></component></ajax-response>"


def holding(name, status, path):
    url = f"https://www.helgebiblioteken.se/results?p_p_resource_id={path}"
    return f"""<div class="arena-holding-container">
      <a aria-label="Välj för att visa tillgänglighet på {name}"
         onclick="wicketAjaxGet('{url}',function(){{}})">{name}</a>
      <div class="arena-availability-right"><span>{status}</span></div>
    </div>"""


SEARCH = """<div class="feedbackPanelINFO">Din sökning gav 2 träffar</div>
<div class="arena-record">
  <span class="arena-record-id">record-1</span>
  <div class="arena-record-title"><a href="/results?record=1&amp;agency=HelGe">Station elva</a></div>
  <div class="arena-record-author"><span class="arena-field">Av:</span>
    <span class="arena-value">Mandel, Emily St. John</span></div>
  <div class="arena-record-media"><span class="arena-value">Bok</span></div>
</div>"""


class SearchTests(unittest.TestCase):
    def test_query_uses_separate_indexes_and_escapes_operators(self):
        self.assertEqual(search_query("Station elva", "Mandel"),
                         "((author_index:Mandel OR contributor_index:Mandel)) AND "
                         "((title_index:Station OR titleMain_index:Station) AND "
                         "(title_index:elva OR titleMain_index:elva))")
        self.assertIn(r"title_index:A\:B", search_query("A:B", None))
        self.assertIn(r"author_index:\*", search_query(None, "*"))

    def test_search_preserves_edition_metadata_and_total(self):
        records, total = parse_search(SEARCH)
        self.assertEqual(total, 2)
        self.assertEqual(records[0]["author"], "Mandel, Emily St. John")
        self.assertEqual(records[0]["media"], "Bok")
        self.assertTrue(records[0]["url"].endswith("record=1&agency=HelGe"))

    def test_empty_results_require_explicit_count(self):
        self.assertEqual(parse_search('<span class="feedbackPanelINFO">gav 0 träffar</span>'), ([], 0))
        for source in ("<html>Service unavailable</html>",
                       '<span class="feedbackPanelINFO">gav 3 träffar</span>'):
            with self.assertRaises(CatalogueError):
                parse_search(source)

    def test_ajax_extracts_html_not_javascript_and_rejects_expiry(self):
        root = ajax_fragment(ajax(holding("Gävle stadsbibliotek", "Inne", "fresh"))
                             .replace("</ajax-response>", "<evaluate>danger()</evaluate></ajax-response>"))
        branch, status = holding_links(root)[0]
        self.assertEqual(status, "Inne")
        self.assertTrue(callback_url(branch).endswith("=fresh"))
        self.assertNotIn("danger", "".join(root.itertext()))
        for response in ("<html>Error</html>", "<ajax-response><redirect>login</redirect></ajax-response>"):
            with self.assertRaises(CatalogueError):
                ajax_fragment(response)

    def test_agnes_alias_does_not_match_other_gavle_branches(self):
        self.assertTrue(library_matches("Gävle stadsbibliotek", "Agnes kulturhus"))
        self.assertFalse(library_matches("Andersbergs bibliotek", "Agnes"))
        self.assertTrue(library_matches("Gävle stadsbibliotek", "stadsbibliotek"))
        self.assertIsNone(availability("Under transport"))
        self.assertFalse(availability("Inte inne"))

    def test_counts_sum_multiple_copy_locations_and_preserve_details(self):
        root = HTMLTree("<div>Avdelning: Plan 4 Hylla: Hce Totalt: 1 Inne: 1</div>"
                        "<div>Hylla: Magasin Totalt: 2 Inne: 0</div>").root
        result = copy_details(root)
        self.assertEqual(result["counts"], {"total": 3, "available": 1})
        self.assertIn("Hylla: Hce", result["details"])

    def test_fresh_callbacks_are_followed_in_order_and_filtered(self):
        client = Client()
        initial = """<script>wicketAjaxGet('https://www.helgebiblioteken.se/results?p_p_resource_id=
        %3ArecordPanel%3AholdingsPanel%3A%3AIBehaviorListener%3A0%3A',callback)</script>"""
        initial = initial.replace("\n        ", "")
        client.get = Mock(side_effect=[
            initial,
            ajax(holding("Gävle folkbibliotek", "Inne", "municipality-fresh")),
            ajax(holding("Andersbergs bibliotek", "Inne", "other-branch") +
                 holding("Gävle stadsbibliotek", "Inne", "branch-fresh")),
            ajax("<div>Avdelning: Skönlitteratur, plan 4 Placering: Dystopier "
                 "Hylla: Hce Totalt: 1 Inne: 1</div>"),
        ])
        results = client.holdings("https://www.helgebiblioteken.se/results?record=1",
                                  "Gävle", "Agnes kulturhus")
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0]["library"], "Gävle stadsbibliotek")
        self.assertEqual(results[0]["counts"], {"total": 1, "available": 1})
        urls = [call.args[0] for call in client.get.call_args_list]
        self.assertTrue(urls[2].endswith("=municipality-fresh"))
        self.assertTrue(urls[3].endswith("=branch-fresh"))
        self.assertFalse(any("other-branch" in url for url in urls))

    def test_agnes_search_scopes_query_and_reuses_single_result(self):
        args = argparse.Namespace(title="liftarens guide", author=None, city=None,
                                  library="Agnes kulturhus", available=False,
                                  limit=10, catalogue_only=False)
        client = Client()
        url = "https://www.helgebiblioteken.se/results?record=1"
        client.get = Mock(side_effect=[
            f"<script>location.replace('{url}');</script>",
            '<div class="arena-catalogue-detail"><span class="arena-record-id">1</span>'
            '<div class="arena-detail-title">Liftarens guide till galaxen</div>'
            '<div class="arena-detail-media"><span class="arena-value">Bok</span></div>'
            "<script>wicketAjaxGet('https://www.helgebiblioteken.se/results?"
            "p_p_resource_id=:recordPanel:holdingsPanel::IBehaviorListener:0:')</script></div>",
            ajax(holding("Bollnäs folkbibliotek", "Inne", "other-city") +
                 holding("Gävle folkbibliotek", "Inne", "gavle")),
            ajax(holding("Gävle stadsbibliotek", "Inte inne", "central")),
            ajax("<div>Totalt: 1 Inne: 0</div>"),
        ])
        result = run(args, client)
        calls = [call.args[0] for call in client.get.call_args_list]
        self.assertIn("branchId_index:", unquote_plus(calls[0]))
        self.assertEqual(len(calls), 5)
        self.assertEqual(calls.count(url), 1)
        self.assertTrue(calls[3].endswith("=gavle"))
        self.assertEqual(result["total_catalogue_matches"], 1)
        self.assertEqual(result["books"][0]["media"], "Bok")
        self.assertFalse(result["books"][0]["holdings"][0]["available"])

    def test_partial_title_without_author_skips_holdings_in_catalogue_mode(self):
        args = argparse.Namespace(title="Station", author=None, city=None, library=None,
                                  available=False, limit=10, catalogue_only=True)
        client = Mock()
        client.get.return_value = SEARCH.replace("2 träffar", "1 träff")
        result = run(args, client)
        self.assertEqual(result["books"][0]["title"], "Station elva")
        self.assertNotIn("author_index", result["search_url"])
        self.assertNotIn("branchId_index", result["search_url"])
        self.assertFalse(result["availability_checked"])
        self.assertNotIn("holdings", result["books"][0])
        client.holdings.assert_not_called()

    def test_empty_filtered_partial_search_still_reports_truncation(self):
        args = argparse.Namespace(title="Station", author=None, city="Gävle",
                                  library=None, available=True, limit=1, catalogue_only=False)
        client = Mock()
        client.get.return_value = SEARCH
        client.holdings.return_value = [{"available": False}]
        result = run(args, client)
        self.assertEqual(result["books"], [])
        self.assertTrue(result["truncated"])
        self.assertEqual(result["records_checked"], 1)

    @patch("search.time.sleep")
    def test_rate_limit_honors_retry_after_and_other_errors_propagate(self, sleep):
        headers = Message()
        headers["Retry-After"] = "30"
        client = Client()
        response = Mock()
        response.url = "https://www.helgebiblioteken.se/search"
        response.read.return_value = b"ok"
        response.__enter__ = Mock(return_value=response)
        response.__exit__ = Mock(return_value=False)
        client.opener.open = Mock(side_effect=[
            HTTPError(response.url, 429, "Too many requests", headers, None), response,
        ])
        with patch("sys.stderr", new_callable=StringIO) as stderr:
            self.assertEqual(client.get(response.url), "ok")
            self.assertIn("retrying", stderr.getvalue())
        sleep.assert_any_call(30)
        client.opener.open.side_effect = HTTPError(response.url, 500, "Error", headers, None)
        with self.assertRaises(HTTPError):
            client.get(response.url)


if __name__ == "__main__":
    unittest.main()
