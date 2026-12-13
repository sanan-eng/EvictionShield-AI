"""Deterministic offline public directory and synthetic-location tests."""

import io
import tempfile
import unittest
from contextlib import redirect_stdout
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import yaml
from pydantic import ValidationError

from core.agents.aid import MAX_SOURCE_AGE_DAYS, aid, load_directory, source_is_current
from core.state import CaseState, DeadlineResult, Jurisdiction, NoticeFacts, RawInput
from data.legal_aid.schema import Directory
from scripts.legal_aid_demo import audit

ROOT = Path(__file__).resolve().parents[1] / "data/legal_aid"
CHECKED = date(2026, 12, 13)
US = "us_lsc_locator"


def case(
    state: str = "CA",
    county: str | None = None,
    city: str | None = None,
    *,
    confirmed: bool = True,
    confidence: float = 1.0,
    summons: bool = False,
    flags: list[str] | None = None,
) -> CaseState:
    """Synthetic case with no private tenant data."""
    return CaseState(
        raw_input=RawInput(),
        facts_confirmed=confirmed,
        facts=NoticeFacts(notice_type="petition_summons" if summons else "pay_or_quit"),
        jurisdiction=Jurisdiction(
            state=state,
            county=county,
            city=city,
            confidence=confidence,
            local_rules_flags=flags or [],
        ),
    )


def ids(state: CaseState, *, as_of: date = CHECKED, root: Path = ROOT) -> list[str | None]:
    """Return stable IDs for a deterministic match."""
    return [item.resource_id for item in aid(state, root, as_of=as_of)["aid"]]


class LegalAidDirectoryTests(unittest.TestCase):
    def test_catalog_counts_and_contact_metadata(self) -> None:
        for code, expected in (("CA", 6), ("NY", 6), ("US", 1)):
            with self.subTest(code=code):
                directory = load_directory(ROOT / f"{code.lower()}.yaml")
                self.assertEqual(directory.state, code)
                self.assertEqual(len(directory.entries), expected)
                for entry in directory.entries:
                    self.assertTrue(source_is_current(entry, CHECKED))
                    self.assertIn(entry.url, entry.source_urls)
                    self.assertTrue(entry.coverage and entry.eligibility)

    def test_ca_los_angeles_urgent(self) -> None:
        resources = aid(
            case("CA", "Los Angeles", "Los Angeles", summons=True), ROOT, as_of=CHECKED
        )["aid"]
        self.assertEqual({r.resource_id for r in resources[:2]}, {"ca_lafla", "ca_stay_housed_la"})
        self.assertTrue(all(r.urgent_priority for r in resources[:2]))
        self.assertEqual(resources[-1].resource_id, US)
        self.assertNotIn("ca_sf_edc", [r.resource_id for r in resources])

    def test_city_scope_is_conservative(self) -> None:
        found = ids(case("CA", "Los Angeles", "Pasadena"))
        self.assertIn("ca_stay_housed_la", found)
        self.assertNotIn("ca_lafla", found)

    def test_city_without_confirmed_county_does_not_match_local(self) -> None:
        self.assertEqual(
            set(ids(case("CA", city="Los Angeles"))),
            {"ca_courts_legal_help", "ca_courts_self_help", US},
        )

    def test_normalized_county_and_city(self) -> None:
        found = ids(case("CA", " Los   Angeles COUNTY ", "santa monica"))
        self.assertIn("ca_lafla", found)
        self.assertIn("ca_stay_housed_la", found)

    def test_sf_and_san_diego_do_not_cross_match(self) -> None:
        sf = ids(case("CA", "San Francisco"))
        sd = ids(case("CA", "San Diego"))
        self.assertIn("ca_sf_edc", sf)
        self.assertNotIn("ca_san_diego_lassd", sf)
        self.assertIn("ca_san_diego_lassd", sd)
        self.assertNotIn("ca_sf_edc", sd)

    def test_nyc_five_counties_and_borough_aliases(self) -> None:
        for county in (
            "Bronx",
            "Kings",
            "Brooklyn",
            "New York",
            "Manhattan",
            "Queens",
            "Richmond",
            "Staten Island",
        ):
            with self.subTest(county=county):
                found = ids(case("NY", county, summons=True))
                self.assertEqual(
                    set(found[:2]), {"ny_housing_court_answers", "ny_nyc_tenant_helpline"}
                )
                self.assertNotIn("ny_eviction_defender", found)

    def test_ny_upstate_and_long_island(self) -> None:
        for county in ("Erie", "Nassau", "Suffolk", "Westchester", "St. Lawrence"):
            with self.subTest(county=county):
                found = ids(case("NY", county))
                self.assertIn("ny_eviction_defender", found)
                self.assertNotIn("ny_nyc_tenant_helpline", found)
        self.assertIn("ny_lasnny", ids(case("NY", "St Lawrence County")))

    def test_ny_unknown_county_never_assumed_outside_nyc(self) -> None:
        for county in (None, "Unknown", "Incorrect county"):
            with self.subTest(county=county):
                self.assertEqual(
                    set(ids(case("NY", county))), {"ny_lawhelp", "ny_courts_homes", US}
                )

    def test_unknown_or_unconfirmed_locations_get_national_only(self) -> None:
        candidates = [
            case("CA", "Los Angeles", "Los Angeles", confirmed=False),
            case("NY", "Kings", confidence=0.79),
            case("CA", "San Francisco", flags=["CONFIRM_LOCATION"]),
            case("TX", "Harris"),
            CaseState(raw_input=RawInput()),
        ]
        for candidate in candidates:
            with self.subTest(location=candidate.jurisdiction):
                self.assertEqual(ids(candidate), [US])

    def test_local_rules_review_flag_does_not_block_referrals(self) -> None:
        self.assertIn(
            "ca_stay_housed_la",
            ids(case("CA", "Los Angeles", flags=["TODO_VERIFY_LOCAL_RULES"])),
        )

    def test_urgent_deadline_prioritizes_intake_without_changing_matches(self) -> None:
        state = case("CA", "San Diego")
        before = ids(state)
        state.deadline = DeadlineResult(
            calculation_steps=[],
            rule_id="TEST-ONLY",
            source_url="TEST-ONLY",
            urgent=True,
            synthetic=True,
        )
        after = ids(state)
        self.assertEqual(set(before), set(after))
        self.assertEqual(after[0], "ca_san_diego_lassd")

    def test_invalid_or_stale_source_returns_no_stale_phone(self) -> None:
        for day in (CHECKED - timedelta(days=1), CHECKED + timedelta(days=MAX_SOURCE_AGE_DAYS + 1)):
            with self.subTest(day=day):
                results = aid(case("CA", "Los Angeles", "Los Angeles"), ROOT, as_of=day)["aid"]
                self.assertEqual(len(results), 1)
                self.assertIsNone(results[0].url)
                self.assertIsNone(results[0].phone)
                self.assertIn("No current", results[0].name)

    def test_freshness_boundary(self) -> None:
        entry = load_directory(ROOT / "ca.yaml").entries[0]
        self.assertTrue(source_is_current(entry, CHECKED + timedelta(days=MAX_SOURCE_AGE_DAYS)))
        self.assertFalse(source_is_current(entry, CHECKED - timedelta(days=1)))

    def test_corrupt_state_yaml_falls_back_to_national(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "ca.yaml").write_text("bad: [", encoding="utf-8")
            (root / "us.yaml").write_bytes((ROOT / "us.yaml").read_bytes())
            self.assertEqual(ids(case("CA", "Los Angeles"), root=root), [US])

    def test_mismatched_state_yaml_falls_back_to_national(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "ca.yaml").write_bytes((ROOT / "ny.yaml").read_bytes())
            (root / "us.yaml").write_bytes((ROOT / "us.yaml").read_bytes())
            self.assertEqual(ids(case("CA"), root=root), [US])

    def test_pending_entry_and_missing_root_not_displayed(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root / "ca.yaml").write_text(
                "state: CA\nentries:\n  - name: TODO_VERIFY\n    status: TODO_VERIFY\n",
                encoding="utf-8",
            )
            self.assertEqual(ids(case("CA"), root=root), [None])

    def test_source_allowlist_rejects_unsafe_url(self) -> None:
        for unsafe in (
            "http://www.lsc.gov/page",
            "https://www.lsc.gov.evil.test/page",
            "https://user@www.lsc.gov/page",
            "https://www.lsc.gov:444/page",
        ):
            with self.subTest(unsafe=unsafe):
                raw = yaml.safe_load((ROOT / "us.yaml").read_text(encoding="utf-8"))
                raw["entries"][0]["url"] = unsafe
                raw["entries"][0]["source_urls"] = [unsafe]
                with self.assertRaises(ValidationError):
                    Directory.model_validate(raw)

    def test_source_checked_requires_checked_date_and_source(self) -> None:
        for field in ("source_checked_on", "source_urls", "coverage", "eligibility"):
            with self.subTest(field=field):
                raw = yaml.safe_load((ROOT / "us.yaml").read_text(encoding="utf-8"))
                raw["entries"][0].pop(field)
                with self.assertRaises(ValidationError):
                    Directory.model_validate(raw)

    def test_duplicate_ids_and_placeholder_fields_blocked(self) -> None:
        raw = yaml.safe_load((ROOT / "us.yaml").read_text(encoding="utf-8"))
        raw["entries"].append(raw["entries"][0].copy())
        with self.assertRaises(ValidationError):
            Directory.model_validate(raw)
        raw["entries"].pop()
        raw["entries"][0]["description"] = "TODO_VERIFY"
        with self.assertRaises(ValidationError):
            Directory.model_validate(raw)

    def test_no_network_and_no_private_data_in_referrals(self) -> None:
        state = case("CA", "Los Angeles", "Los Angeles")
        assert state.facts is not None
        state.facts.tenant_name = "FICTIONAL_PRIVATE_TENANT"
        state.facts.property_address = "FICTIONAL_PRIVATE_ADDRESS"
        with patch("urllib.request.urlopen", side_effect=AssertionError("network prohibited")):
            resources = aid(state, ROOT, as_of=CHECKED)["aid"]
        for item in resources:
            text = item.model_dump_json()
            self.assertNotIn("FICTIONAL_PRIVATE", text)
            self.assertFalse(item.synthetic)
            self.assertTrue(item.url and item.source_checked_on)

    def test_notice_specific_resource_filters(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            raw = yaml.safe_load((ROOT / "ca.yaml").read_text(encoding="utf-8"))
            raw["entries"] = [raw["entries"][0]]
            entry = raw["entries"][0]
            entry["notice_types"] = ["petition_summons"]
            (root / "ca.yaml").write_text(yaml.safe_dump(raw), encoding="utf-8")
            self.assertEqual(ids(case("CA"), root=root), [None])
            self.assertEqual(ids(case("CA", summons=True), root=root), [entry["resource_id"]])

    def test_audit_reads_only_catalogs(self) -> None:
        with (
            patch("scripts.legal_aid_demo.ROOT", ROOT),
            patch("scripts.legal_aid_demo.date") as fake_date,
        ):
            fake_date.today.return_value = CHECKED
            out = io.StringIO()
            with redirect_stdout(out):
                self.assertEqual(audit(), 0)
            self.assertIn("13 current; 0 pending/stale; 0 invalid", out.getvalue())
