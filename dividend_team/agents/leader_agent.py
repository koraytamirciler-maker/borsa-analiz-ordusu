"""
Dividend Team Leader - Temettu Grubu Baskani

Is basinda:
- Tum temettu ajanlarini denetler ve izler
- Calisma sonrasi mükemmel oldugunda onay verir
- Nihai karar verici
- X sablonlari, gerceklesme bildirimleri ve haftalik getiri analizini koordine eder
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import logging

from .base import BaseDividendAgent, DividendResult, DividendAgentStatus
from .verification_agent import VerificationAgent
from .scout_agent import ScoutAgent
from .history_agent import HistoryAgent
from .tax_agent import TaxAgent
from .simulator_agent import SimulatorAgent
from .realization_agent import RealizationAgent
from .weekly_return_agent import WeeklyReturnAgent
from .x_template_agent import XTemplateAgent
from .x_writer_agent import XWriterAgent
from ..config import USE_MOCK_DATA

logger = logging.getLogger(__name__)


class DividendTeamLeader(BaseDividendAgent):
    """Temettu grubunun baskani, onay veren ve denetleyen ajan."""

    def __init__(self, use_mock_data: bool = USE_MOCK_DATA):
        super().__init__("Temettu Grubu Baskani", use_mock_data=use_mock_data)
        self.team: List[BaseDividendAgent] = [
            VerificationAgent(use_mock_data=use_mock_data),
            ScoutAgent(use_mock_data=use_mock_data),
            HistoryAgent(use_mock_data=use_mock_data),
            TaxAgent(use_mock_data=use_mock_data),
            SimulatorAgent(use_mock_data=use_mock_data),
            RealizationAgent(use_mock_data=use_mock_data),
            WeeklyReturnAgent(use_mock_data=use_mock_data),
            XTemplateAgent(use_mock_data=use_mock_data),
            XWriterAgent(use_mock_data=use_mock_data),
        ]
        self.roles = {
            "Dogrulama Ajani": "Gecmis islem dogrulama ve tahmin basarisi",
            "Temettu Arama Ajani (Scout)": "Midas uzerinden temettu hisseleri arama",
            "Gecmis Getiri Ajani": "Gecmis getiri ve dolar bazli getiri",
            "Vergi Ajani (Turkiye)": "Vergi dilimi ve brut/net gelir",
            "Simulasyon Ajani": "Yatirim senaryolari ve grafik verileri",
            "Gerceklestirme Ajani": "Tahminlerin gerceklesmesi kontrolu",
            "Haftalik Getiri Ajani": "1 haftalik getiri analizi",
            "X Sablon Ajani": "X platformu icin hazir paylasim sablonlari",
            "X Yazari Ajani": "Temettu analizleri X postlarina cevirir",
        }
        self.approved = False

    def _execute(self, context: Dict[str, Any]) -> DividendResult:
        results: Dict[str, DividendResult] = {}

        # 1. Once dogrulama ajani calisir (temel kontrol)
        verification = self.team[0]
        v_res = verification.run(context)
        results[verification.name] = v_res

        # 2. Scout - temettu hisselerini bul
        scout = self.team[1]
        s_res = scout.run(context)
        results[scout.name] = s_res

        top_pick = s_res.data.get("top_pick") or {}

        # 3. History - gecmis getiri (scout'dan top_pick'i alir)
        history_ctx = dict(context)
        history_ctx["top_pick"] = top_pick
        history = self.team[2]
        h_res = history.run(history_ctx)
        results[history.name] = h_res

        # 4. Tax - brut/net (history'dan yearly dividend'i alir)
        tax_ctx = dict(context)
        tax_ctx["annual_dividend_usd"] = h_res.data.get("annual_dividend_usd", 0)
        tax_ctx["shares"] = context.get("shares", 100)
        tax_ctx["usd_try_rate"] = context.get("usd_try_rate", 34.0)
        tax = self.team[3]
        t_res = tax.run(tax_ctx)
        results[tax.name] = t_res

        # 5. Simulator - yatirim senaryolari
        sim_ctx = dict(context)
        sim_ctx["ticker"] = top_pick.get("ticker", "-")
        # Picker "current_price" ve "annual_dividend" dondurur (esikli anahtarlarla)
        sim_ctx["price_usd"] = top_pick.get(
            "current_price", top_pick.get("price_usd", 0)
        )
        sim_ctx["annual_dividend_usd"] = top_pick.get(
            "annual_dividend", top_pick.get("annual_dividend_usd", 0)
        )
        sim_ctx["net_dividend_usd_per_share"] = (
            t_res.data.get("net_usd", 0) / tax_ctx["shares"]
            if tax_ctx["shares"] > 0 else 0
        )
        sim = self.team[4]
        sim_res = sim.run(sim_ctx)
        results[sim.name] = sim_res

        # 6. Realization - gecmis tahminlerin gerceklesmesi
        real_ctx = dict(context)
        real = self.team[5]
        r_res = real.run(real_ctx)
        results[real.name] = r_res

        # 7. Weekly Return - 1 haftalik getiri
        weekly_ctx = dict(context)
        weekly = self.team[6]
        w_res = weekly.run(weekly_ctx)
        results[weekly.name] = w_res

        # 8. X Template - X platformu sablonlari (tum onceki verileri alir)
        x_ctx = dict(context)
        x_ctx["leader"] = {
            "top_pick": top_pick,
            "approved": self.approved,
            "hit_rate_percent": v_res.data.get("hit_rate_percent", 0),
        }
        x_ctx["simulator"] = sim_res.data if sim_res else {}
        x_ctx["tax"] = t_res.data if t_res else {}
        x_ctx["weekly"] = w_res.data if w_res else {}
        x_ctx["realization"] = r_res.data if r_res else {}
        x_tpl = self.team[7]
        x_res = x_tpl.run(x_ctx)
        results[x_tpl.name] = x_res

        # 9. X Writer - analizleri dogrudan X postuna cevirir
        writer = self.team[8]
        w2_res = writer.run(x_ctx)
        results[writer.name] = w2_res

        # 10. Baskani onaylama kararı
        all_ok = all(r.status == DividendAgentStatus.COMPLETED for r in results.values())
        hit_rate = v_res.data.get("hit_rate_percent", 0)
        has_top_pick = top_pick is not None and top_pick.get("ticker")

        self.approved = all_ok and hit_rate >= 50.0 and has_top_pick

        approval_status = "ONAYLANDI" if self.approved else "REDDEDILDI / DEGISTIRILMELI"
        self.status = DividendAgentStatus.APPROVED if self.approved else DividendAgentStatus.REJECTED

        summary = (
            f"BASKANI ONAYI: {approval_status} | "
            f"Secilen hisse: {top_pick.get('ticker', '-')} | "
            f"Tahmin basarisi: %{hit_rate:.1f} | "
            f"X Sablon: {x_res.data.get('template_count', 0)} adet"
        )

        return DividendResult(
            agent_name=self.name,
            timestamp=datetime.now(),
            status=self.status,
            data={
                "results": {k: v.to_dict() for k, v in results.items()},
                "top_pick": top_pick,
                "approved": self.approved,
                "approval_status": approval_status,
                "hit_rate_percent": hit_rate,
                "team_count": len(self.team),
                "x_templates": x_res.data.get("templates", []),
                "x_posts": w2_res.data.get("posts", []),
                "x_post_count": w2_res.data.get("post_count", 0),
                "realizations": r_res.data.get("realizations", []),
                "weekly_analysis": w_res.data.get("weekly_analysis", []),
            },
            summary=summary,
            confidence=0.90 if self.approved else 0.40,
            metadata={"leader_approved": self.approved},
        )

    def get_team_status(self) -> Dict[str, str]:
        return {a.name: a.status.value for a in self.team}
