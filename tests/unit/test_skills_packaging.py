"""The windows-expert skill ships inside the package and is served from there."""

from pathlib import Path

import windows_operations_mcp
from windows_operations_mcp.web import _read_skill

PKG_SKILL = Path(windows_operations_mcp.__file__).parent / "skills" / "windows-expert"


def test_skill_is_inside_the_package():
    assert (PKG_SKILL / "SKILL.md").is_file()


def test_read_skill_splits_frontmatter():
    skill = _read_skill(PKG_SKILL)
    assert skill["name"] == "windows-expert"
    assert skill["description"].startswith("Windows administration")
    assert skill["content"].startswith("# Windows Operations Expert")
    assert "---\nname:" not in skill["content"]


def test_read_skill_without_frontmatter(tmp_path):
    (tmp_path / "SKILL.md").write_text("# Plain\nbody\n", encoding="utf-8")
    assert _read_skill(tmp_path) == {"name": tmp_path.name, "description": "", "content": "# Plain\nbody\n"}


def test_skill_cites_only_registered_tools():
    """Every winops_* name in the skill must be a tool the server registers."""
    import asyncio
    import re

    from windows_operations_mcp.mcp_server import mcp, register_all_tools

    register_all_tools()
    registered = {t.name for t in asyncio.run(mcp.list_tools())}
    cited = set(re.findall(r"\bwinops_[a-z_]+[a-z]", (PKG_SKILL / "SKILL.md").read_text(encoding="utf-8")))
    wildcard_prefixes = {name for name in cited if not any(t.startswith(name) for t in registered)}
    assert not wildcard_prefixes, f"skill cites unknown tools: {sorted(wildcard_prefixes)}"
    for name in ("agentic_system_hardening", "autonomous_troubleshooter"):
        assert name in registered
