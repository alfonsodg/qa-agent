"""Estandares en datos: el JSON manda y el codigo obedece."""

from qa_agent import standards
from qa_agent.l1 import STANDARDS as L1
from qa_agent.l2 import _STANDARDS as L2
from qa_agent.l3 import JUDGE_PROMPT


def test_json_tiene_los_tres_niveles():
    data = standards.load()
    assert set(data) == {"l1", "l2", "l3"}
    assert len(data["l3"]) == 7
    assert all({"id", "check"} <= set(c) for c in data["l3"])


def test_prompt_del_juez_sale_del_json():
    for criterion in standards.load()["l3"]:
        assert f"[{criterion['id']}]" in JUDGE_PROMPT


def test_toda_regla_tiene_estandar():
    assert L1 and L2
    assert all(ref for ref in list(L1.values()) + list(L2.values()))
