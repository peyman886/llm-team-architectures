"""The team architectures. ``ARCHITECTURES`` maps the name used in run ids to the class."""

from __future__ import annotations

from teamlab.architectures.base import Architecture, TeamContext
from teamlab.architectures.contract_net import ContractNet
from teamlab.architectures.faulty_peer import GuardedFaultyTeam, TrustingFaultyTeam
from teamlab.architectures.free_text_team import FreeTextTeam
from teamlab.architectures.single_agent import SingleAgent
from teamlab.architectures.sop_pipeline import SopPipeline

ARCHITECTURES: dict[str, type[Architecture]] = {
    cls.name: cls
    for cls in (SingleAgent, FreeTextTeam, SopPipeline, ContractNet, TrustingFaultyTeam, GuardedFaultyTeam)
}

__all__ = ["ARCHITECTURES", "Architecture", "TeamContext"]
