from core.agents.research import live_evidence
from knowledge.web.tavily import HybridSearch, TavilySearch


def test_live_search():
    calls = []

    def transport(key, body):
        calls.append(body)
        return {
            "results": [
                {
                    "url": "https://selfhelp.courts.ca.gov/test",
                    "content": "Synthetic fixture sentence.",
                },
                {"url": "https://selfhelp.courts.ca.gov.evil.test/test", "content": "Bad."},
            ]
        }

    live = TavilySearch("fake", transport)
    assert not live.search("private tenant name", "CA")
    chunks = live.search("pay_or_quit", "CA")
    assert len(chunks) == 1 and chunks[0].authority_level == "live_unverified"
    assert live.search("pay_or_quit", "CA") == chunks
    assert len(calls) == 1
    assert not live.search("rent_demand", "NY")
    result = live_evidence(chunks, "CA")
    assert "UNVERIFIED" in result.summary and len(result.citations) == 1
    assert not live_evidence(chunks, "NY").citations


def test_local_first():
    class Local:
        def search(self, query, state, topics=None):
            return [chunk]

    live = TavilySearch(
        "fake",
        lambda key, body: {
            "results": [{"url": "https://selfhelp.courts.ca.gov/test", "content": "Fixture."}]
        },
    )
    chunk = live.search("pay_or_quit", "CA")[0].model_copy(update={"authority_level": "court"})
    assert HybridSearch(Local(), None).search("pay_or_quit", "CA") == [chunk]
