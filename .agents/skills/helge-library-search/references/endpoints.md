# Public HelGe endpoints

Confirmed with `agent-browser` network monitoring on 2026-12-19.
Origin: `https://www.helgebiblioteken.se`. No public JSON API was observed.

## Search

The advanced-search form uses a Wicket **POST** on `/extended-search` and
redirects to a replayable **GET** on `/search` with these parameters:

| Parameter | Value |
| --- | --- |
| `p_p_id` | `searchResult_WAR_arenaportlet` |
| `p_p_lifecycle` | `1` |
| `p_p_state` | `normal` |
| `p_r_p_arena_urn:arena_search_type` | `solr` |
| `p_r_p_arena_urn:arena_search_query` | URL-encoded indexed query |
| `p_r_p_arena_urn:arena_sort_advice` | `field=Relevance&direction=Descending` |

Observed title/author query:

```text
(author_index:Mandel OR contributor_index:Mandel) AND
((title_index:Station OR titleMain_index:Station) AND
 (title_index:elva OR titleMain_index:elva))
```

The script recreates this query, escaping Lucene punctuation. Parse
`.arena-record` with title link, record ID, author, year, language and media.
The `.feedbackPanelINFO` text supplies the total number of matches.
Follow the returned title URL, preserving query parameters and session.

Selecting Gävle folkbibliotek and Gävle stadsbibliotek in advanced search
prepends `branchId_index:<escaped agency|organisation|branch> AND` to the
query. This public filter identifies holdings, not current availability.
Refresh the identifier from the form if it changes. For one hit the search
page may contain `location.replace` instead of a list. Extract only the
HelGe `/results` URL and reuse that detail response for the holdings callback.

## Availability

1. **GET `/results`**: the search result's title URL loads the edition.
2. Find the initial `wicketAjaxGet('...')` callback whose decoded
   `p_p_resource_id` contains
   `:recordPanel:holdingsPanel::IBehaviorListener:`.
3. **GET that callback**, with `Wicket-Ajax: true` and the same cookie jar.
   It returns XML `<ajax-response>` with HTML inside `<component>` CDATA.
4. Parse `.arena-holding-container` links, then **GET the municipality's
   onclick callback** to obtain branches.
5. **GET the branch's onclick callback** to obtain individual copy details.

Each callback uses `/results` with `p_p_id=crDetailWicket_WAR_arenaportlet`,
`p_p_lifecycle=2`, `p_p_mode=view`, `p_p_cacheability=cacheLevelPage` and a
URL-encoded `p_p_resource_id`. Its Wicket interface includes a runtime page
ID, component path, branch indexes and `IBehaviorListener:0:`.
These are session-bound: derive them anew, serially. Do not reuse sample URLs.
Extract HTML components only; never evaluate returned scripts.
The site can return HTTP 429 even on public requests. Keep requests serial,
respect `Retry-After`, and surface exhausted retries instead of returning
an empty catalogue result.

Branch status is in `.arena-availability-right`: **Inne** / **Inte inne**.
Copy details include **Totalt**, **Inne**, **Avdelning**, **Placering**, **Hylla**
and, where applicable, loan information. Preserve the raw details alongside
summed counts; never infer branch availability from municipality status.

Browser toggles were unreliable during discovery. A same-session browser
`fetch` of the extracted onclick URL with `Wicket-Ajax: true` returned the
expected XML and allowed comparison with the public catalogue.

## Gävle / Agnes naming

The municipality's official [contact page](https://www.gavle.se/kultur-och-fritid/bibliotek/stadsbiblioteket/kontakt-och-oppettider-for-stadsbiblioteket-i-gavle/)
names the facility **Stadsbiblioteket – Agnes Kulturhus** at Slottstorget 1,
Gävle. The HelGe holdings still name this branch **Gävle stadsbibliotek**.

Discovery example (a live observation, not a stored availability guarantee):
**Station elva**, Emily St. John Mandel, Swedish printed book, 2020,
record `232a86b0-f561-4ebd-a64d-90d25f67cb5a`:
Gävle stadsbibliotek **Inne**, total 1 / available 1,
department **Skönlitteratur, plan 4**, placement **Dystopier**, shelf **Hce**.
