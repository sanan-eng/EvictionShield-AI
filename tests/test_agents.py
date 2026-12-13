from datetime import date

from core.agents.aid import aid
from core.agents.drafting import drafting
from core.agents.planner import planner
from core.agents.research import research
from core.llm.gateway import Gateway
from core.llm.providers.fake import FakeProvider
from core.state import CaseState, DeadlineResult, Jurisdiction, NoticeFacts, RawInput
from knowledge.schema import Chunk


def case():
    return CaseState(
        raw_input=RawInput(),
        facts_confirmed=True,
        facts=NoticeFacts(
            notice_type="pay_or_quit", service_date=date(2030, 1, 1), delivery_method="personal"
        ),
        jurisdiction=Jurisdiction(state="CA", confidence=1),
    )


def test_unverified(tmp_path):
    state = case()
    result = planner(state)
    assert result["deadline"].response_deadline is None
    state.deadline = result["deadline"]
    drafts = drafting(state)["drafts"]
    assert drafts and all(not d.approved for d in drafts)
    assert all("No response deadline established" in d.verify_warning for d in drafts)
    # A missing directory still yields a general referral; deadline review is
    # independent of public-source-checked organization information.
    assert aid(state, root=tmp_path)["aid"][0].url is None


def test_drafts():
    state = case()
    state.deadline = DeadlineResult(
        response_deadline=date(2030, 1, 2), calculation_steps=[], rule_id="TEST", source_url="TEST"
    )
    drafts = drafting(state)["drafts"]
    assert len(drafts) == 3
    assert all(d.review_required and not d.approved and d.disclaimer for d in drafts)


def test_research():
    class Search:
        def search(self, query, state, topics=None):
            return [
                Chunk(
                    chunk_id="a",
                    text="Synthetic example sentence.",
                    state="CA",
                    source_url="https://example.test",
                    section="Fixture",
                    authority_level="court",
                    topic_tags=["pay_or_quit"],
                    retrieved_date=date(2030, 1, 1),
                )
            ]

    gateway = Gateway(
        [
            FakeProvider(
                [
                    '{"claims":[{"sentence":"Synthetic example sentence.","chunk_ids":["a"]},'
                    '{"sentence":"Invented claim.","chunk_ids":["a"]},'
                    '{"sentence":"Missing citation.","chunk_ids":[]}]}'
                ]
            )
        ]
    )
    result = research(case(), Search(), gateway)["rights"]
    assert len(result.citations) == 1 and result.removed_claims == 2
    assert "Invented claim" not in result.summary
