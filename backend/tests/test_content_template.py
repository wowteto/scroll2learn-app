from __future__ import annotations

from pathlib import Path

from sqlalchemy import func, select

from app.quiz_tiers import TIERS
from app.models import KnowledgeNode

ROOT = Path(__file__).resolve().parents[1]


def test_hook_template_covers_all_subjects_and_bans_cheap_hooks():
    text = (ROOT.parent / "docs" / "HOOK-TEMPLATE.md").read_text(encoding="utf-8")
    for hook in ("反差", "代价", "悬念", "处境", "数字"):
        assert hook in text
    for banned in ("你知道吗", "众所周知", "让我们一起探索"):
        assert banned in text  # 出现在「禁止」清单里


def test_post_generate_prompt_contains_hook_rules():
    prompt = (ROOT / "prompts" / "post_generate.md").read_text(encoding="utf-8")
    assert "钩子" in prompt
    assert "你以为 X，其实 Y" in prompt
    assert "禁止" in prompt
    assert "暂无可靠来源" in prompt


def test_every_seeded_node_has_at_least_two_valid_tiers(client):
    from app.database import SessionLocal

    with SessionLocal() as db:
        nodes = db.scalars(select(KnowledgeNode).where(KnowledgeNode.status == "published")).all()
        assert len(nodes) >= 40
        missing = []
        for node in nodes:
            tiers = (node.quiz or {}).get("tiers") if isinstance(node.quiz, dict) else None
            if not isinstance(tiers, list) or len(tiers) < 2:
                missing.append(node.slug)
                continue
            for tier in tiers:
                assert tier.get("question"), node.slug
                options = tier.get("options") or []
                assert len(options) >= 2, node.slug
                assert 0 <= int(tier.get("answer", -1)) < len(options), node.slug
                assert tier.get("explanation"), node.slug
        assert not missing, f"missing tiers: {missing}"


def test_quiz_tier_catalog_matches_nodes():
    assert len(TIERS) >= 45
    for slug, tiers in TIERS.items():
        assert len(tiers) == 2, slug
        for tier in tiers:
            assert len(tier["options"]) >= 2
            assert 0 <= tier["answer"] < len(tier["options"])
