"""
infrastructure/clients/europepmc_client.py

Client for the Europe PubMed Central (Europe PMC) REST API.

API Documentation:
    https://europepmc.org/RestfulWebService

Endpoint:
    GET https://www.ebi.ac.uk/europepmc/webservices/rest/search

Request Parameters:
    query      : Search string — molecule name, MeSH term, or full query
    format     : Always 'json'
    pageSize   : Results per request (max 1000, we use 10)
    resultType : 'core' returns full metadata; 'lite' returns summary only
    sort       : 'RELEVANCE' or 'CITED desc' for popularity-sorted results

Response Structure:
    {
      "version": "6.9",
      "hitCount": 45231,
      "nextCursorMark": "AoE=...",
      "resultList": {
        "result": [
          {
            "id": "PMC1234567",
            "source": "PMC",
            "pmid": "12345678",
            "title": "Metformin reduces...",
            "abstractText": "...",
            "journalTitle": "Nature Medicine",
            "pubYear": "2022",
            "citedByCount": 142,
            "authorString": "Smith J, ...",
            "meshHeadings": { "meshHeading": [...] }
          },
          ...
        ]
      }
    }

Timeout Strategy:
    connect: 10s — EBI servers in Hinxton, UK, generally fast
    read:    30s — 'core' result type returns more data per record

Retry Strategy:
    3 attempts with exponential backoff (2s, 4s, 8s).
    Retries on timeout and 5xx. Does not retry on 4xx.

Rate Limit Notes:
    No hard rate limit for the public API.
    EBI recommends polite use: < 10 req/s.
    We run 1 request per user query so this is never a concern.

Known Limitations:
    - Search matches all fields (title, abstract, MeSH). A common drug name
      like "Aspirin" returns tens of thousands of results; we return top 10.
    - Literature coverage is strong for post-2000 papers. Pre-2000 coverage
      is inconsistent.
    - abstractText may be null for older papers or conference proceedings.
    - citedByCount is updated nightly, not real-time.
"""

import logging

from app.core.config import settings
from app.infrastructure.clients._base_client import BaseAPIClient

logger = logging.getLogger(__name__)


class EuropePMCClient(BaseAPIClient):
    """
    Fetches scientific literature records from Europe PMC REST API.

    Returns raw API response dicts — no domain model conversion here.
    The Literature Agent is responsible for interpreting the data.
    """

    _client_name = "EuropePMC"

    async def search_molecule(self, molecule_name: str) -> dict:
        """
        Search Europe PMC for publications about a molecule.

        The query combines the molecule name with MeSH-style scope limiting
        to pharmaceutical/clinical literature. Without scoping, very common
        names return hundreds of thousands of results.

        Args:
            molecule_name: Drug or molecule name (e.g. "Metformin").

        Returns:
            Raw API response dict with keys: hitCount, resultList.
            Returns {} on any failure.
        """
        url = f"{settings.EUROPEPMC_BASE_URL}/search"

        # Scope the search to exact compound name + Medline/PMC sources for precision
        clean_name = molecule_name.strip().strip('"')
        query = f'"{clean_name}" AND (SRC:MED OR SRC:PMC)'

        params = {
            "query":      query,
            "format":     "json",
            "pageSize":   settings.EUROPEPMC_PAGE_SIZE,
            "resultType": "core",    # full metadata including abstract
            "sort":       "CITED desc",  # most-cited papers first
        }

        logger.info(
            "[EuropePMC] Searching for '%s' (pageSize=%d, sort=CITED desc)",
            molecule_name, settings.EUROPEPMC_PAGE_SIZE
        )

        result = await self._get(url, params=params)

        if result:
            hit_count = result.get("hitCount", 0)
            returned  = len(result.get("resultList", {}).get("result", []))
            logger.info(
                "[EuropePMC] '%s' → %d total papers, %d returned",
                molecule_name, hit_count, returned
            )
            return result

        logger.warning("[EuropePMC] Empty/503 response for '%s' — trying PubMed E-Utilities fallback", molecule_name)
        return await self._fallback_pubmed(clean_name)

    async def _fallback_pubmed(self, clean_name: str) -> dict:
        """Fallback to NIH PubMed E-Utilities if Europe PMC returns 503/timeout."""
        esearch_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esearch.fcgi"
        esummary_url = "https://eutils.ncbi.nlm.nih.gov/entrez/eutils/esummary.fcgi"
        try:
            search_res = await self._get(
                esearch_url,
                params={
                    "db": "pubmed",
                    "term": f"{clean_name}[Title/Abstract]",
                    "retmode": "json",
                    "retmax": settings.EUROPEPMC_PAGE_SIZE,
                    "sort": "relevance",
                },
            )
            esearch = search_res.get("esearchresult", {})
            id_list = esearch.get("idlist", [])
            hit_count = int(esearch.get("count", len(id_list))) if id_list else 0
            if not id_list:
                return {}

            sum_res = await self._get(
                esummary_url,
                params={"db": "pubmed", "id": ",".join(id_list), "retmode": "json"},
            )
            sum_data = sum_res.get("result", {})
            papers = []
            for pmid in id_list:
                item = sum_data.get(str(pmid))
                if not isinstance(item, dict):
                    continue
                authors = ", ".join(a.get("name", "") for a in item.get("authors", [])[:3] if a.get("name"))
                pub_date = item.get("pubdate", "")
                pub_year = pub_date[:4] if pub_date and pub_date[:4].isdigit() else None
                papers.append({
                    "pmid": str(pmid),
                    "title": item.get("title", "Untitled Publication"),
                    "journalTitle": item.get("fulljournalname") or item.get("source") or "PubMed",
                    "pubYear": pub_year,
                    "authorString": authors or "PubMed Authors",
                    "citedByCount": 0,
                    "abstractText": None,
                })
            if papers:
                logger.info("[PubMed Fallback] '%s' → %d total papers, %d returned", clean_name, hit_count, len(papers))
                return {"hitCount": hit_count, "resultList": {"result": papers}}
        except Exception as exc:
            logger.warning("[PubMed Fallback] Failed for '%s': %s", clean_name, exc)
        return {}
