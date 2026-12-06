"""
Focused unit & integration checks for P0 Market Data Provenance and Patent Data Accuracy.
"""

import unittest
from unittest.mock import patch

from app.domain.agent_state import AgentState
from app.domain.clinical import ClinicalDomain, ClinicalTrialRecord
from app.domain.market import MarketDataPoint, MarketInsightsDomain
from app.domain.patent import PatentLandscapeDomain, PatentRecord
from app.infrastructure.database.market_repository import MarketRepository
from app.infrastructure.database.patent_repository import PatentRepository
from app.services.aggregation_service import AggregationService
from app.services.scoring_service import ScoringService


class TestMarketProvenanceIntegrity(unittest.TestCase):
    def test_openfda_market_signals_exclude_hardcoded_revenue_and_cagr(self):
        fake_fda_response = {
            "meta": {"results": {"total": 12}},
            "results": [
                {
                    "sponsor_name": "STRIDES PHARMA",
                    "openfda": {"pharm_class_epc": ["Nonsteroidal Anti-inflammatory Drug [EPC]"]},
                }
            ],
        }

        class FakeResp:
            status_code = 200
            def json(self):
                return fake_fda_response

        with patch("httpx.Client.get", return_value=FakeResp()):
            domain = MarketRepository().get_by_molecule("Ibuprofen")

        self.assertEqual(domain.provenance, "real")
        self.assertEqual(domain.source, "openFDA Drugs@FDA")
        self.assertIsNone(domain.global_market_size_usd_mn)
        self.assertIsNone(domain.latest_cagr)
        self.assertEqual(domain.data_points[0].competitor_count, 12)

    def test_fallback_market_size_and_cagr_do_not_increase_verified_score(self):
        # Simulated fallback market with huge $3,450M size & 4.8% CAGR must be excluded from overall_score
        sim_market = MarketInsightsDomain(
            molecule_name="Ibuprofen",
            data_points=[
                MarketDataPoint(
                    molecule_name="Ibuprofen",
                    year=2024,
                    region="Global",
                    therapeutic_area="NSAID",
                    market_size_usd_mn=3450.0,
                    cagr_percent=4.8,
                    competitor_count=30,
                    data_source="Baseline Market Estimate (Simulated)",
                )
            ],
            source="Baseline Market Estimate (Simulated)",
            provenance="simulated",
        )
        clinical = ClinicalDomain(
            molecule_name="Ibuprofen",
            trials=[
                ClinicalTrialRecord(
                    nct_id="NCT1",
                    title="Study",
                    status="COMPLETED",
                    phases=["PHASE3"],
                    conditions=["Pain"],
                    lead_sponsor="NIH",
                    start_date="2020-01",
                    completion_date="2022-01",
                    enrollment_count=100,
                )
            ],
            total_found=1,
            provenance="real",
        )
        state = AgentState(molecule_name="Ibuprofen", clinical_trials=clinical, market=sim_market)
        ctx = AggregationService().build_context(state)
        score = ScoringService().calculate(ctx)

        self.assertEqual(score.category_weights["market"], 0.0)
        self.assertEqual(score.market_score, 0.0)
        self.assertEqual(score.overall_score, score.clinical_score)


class TestPatentAccuracyIntegrity(unittest.TestCase):
    def test_ibuprofen_pubchem_patents_are_not_falsely_labeled_active(self):
        class FakeCIDResp:
            status_code = 200
            def json(self):
                return {"IdentifierList": {"CID": [3672]}}

        class FakePatResp:
            status_code = 200
            text = '{"Patent": ["US5215755", "EP0122232"]}'

        with patch("httpx.Client.get", side_effect=[FakeCIDResp(), FakePatResp()]):
            domain = PatentRepository().get_by_molecule("Ibuprofen")

        self.assertEqual(domain.provenance, "real")
        self.assertEqual(len(domain.patents), 2)
        self.assertEqual(len(domain.active_patents), 0)
        self.assertEqual(len(domain.expired_patents), 0)
        self.assertEqual(len(domain.unverified_patents), 2)
        for p in domain.patents:
            self.assertEqual(p.status, "Expiry Unverified")
            self.assertIsNone(p.expiry_date)
        self.assertIn("Expiry Unverified", domain.fto_summary)

    def test_unverified_patents_do_not_trigger_expired_generic_bonus(self):
        patent_domain = PatentLandscapeDomain(
            molecule_name="Ibuprofen",
            patents=[
                PatentRecord(
                    molecule_name="Ibuprofen",
                    patent_number="US5215755",
                    jurisdiction="United States (USPTO)",
                    filing_date=None,
                    expiry_date=None,
                    status="Expiry Unverified",
                    patent_type="Registered Patent / Formulation",
                    assignee="PubChem / WIPO Registry",
                    fto_status="Unverified — Legal Status Unknown",
                    data_source="PubChem Patents (WIPO / USPTO)",
                )
            ],
            source="PubChem / WIPO & USPTO Patents",
            provenance="real",
        )
        state = AgentState(molecule_name="Ibuprofen", patent=patent_domain)
        ctx = AggregationService().build_context(state)
        score = ScoringService().calculate(ctx)

        self.assertEqual(score.score_breakdown.patent_factors["generic_entry_bonus"], 0.0)


if __name__ == "__main__":
    unittest.main()
