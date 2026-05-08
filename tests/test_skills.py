"""Tests for Skills System (Patterns #11-#13)."""

import pytest

from agent_os.skills.activator import SkillActivator
from agent_os.skills.base import Skill
from agent_os.skills.discovery import SkillDiscovery
from agent_os.skills.shell_injector import ShellInjector

# --- Skill Base Tests ---


class TestSkill:
    def test_create_skill(self):
        skill = Skill(
            name="code-review",
            description="Review code for quality",
            path="/skills/code-review/SKILL.md",
            skill_dir="/skills/code-review",
            body="Review instructions here",
        )
        assert skill.name == "code-review"
        assert skill.description == "Review code for quality"
        assert skill.allowed_tools == []

    def test_to_prompt_description_only(self):
        skill = Skill(
            name="refactor",
            description="Refactor code safely",
            body="Step 1: Read, Step 2: Change",
        )
        prompt = skill.to_prompt(include_body=False)
        assert "Refactor code safely" in prompt
        assert "Step 1" not in prompt  # Body not included

    def test_to_prompt_full(self):
        skill = Skill(
            name="refactor",
            description="Refactor code safely",
            body="Step 1: Read, Step 2: Change",
        )
        prompt = skill.to_prompt(include_body=True)
        assert "Step 1" in prompt

    def test_matches_query_by_name(self):
        skill = Skill(name="code-review", description="Review code for quality")
        assert skill.matches_query("Can you do a code review?") is True

    def test_matches_query_by_description(self):
        skill = Skill(name="testing", description="Write and improve unit tests and integration tests")
        assert skill.matches_query("I need to write some tests for my API") is True

    def test_no_match(self):
        skill = Skill(name="code-review", description="Review code for quality")
        assert skill.matches_query("Deploy to production") is False

    def test_parse_allowed_tools(self):
        skill = Skill(name="test", description="test", allowed_tools=["read_file", "write_file"])
        assert "read_file" in skill.allowed_tools
        assert "write_file" in skill.allowed_tools

    def test_parse_frontmatter(self):
        content = """---
name: my-skill
description: My test skill
allowed-tools: read_file, execute
---
# Instructions
Step 1: Do something
"""
        frontmatter, body = Skill._parse_frontmatter(content)
        assert frontmatter["name"] == "my-skill"
        assert frontmatter["description"] == "My test skill"
        assert "Step 1" in body

    def test_parse_frontmatter_no_frontmatter(self):
        content = "# Just markdown\nNo frontmatter here"
        frontmatter, body = Skill._parse_frontmatter(content)
        assert frontmatter == {}
        assert body == content

    def test_from_file(self, tmp_path):
        skill_dir = tmp_path / "my-skill"
        skill_dir.mkdir()
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("""---
name: my-skill
description: A test skill
---

# Instructions
Do the thing.
""")
        skill = Skill.from_file(str(skill_md))
        assert skill is not None
        assert skill.name == "my-skill"
        assert skill.description == "A test skill"

    def test_from_file_not_found(self):
        skill = Skill.from_file("/nonexistent/path/SKILL.md")
        assert skill is None

    def test_from_directory(self, tmp_path):
        skill_dir = tmp_path / "my-skill"
        skill_dir.mkdir()
        skill_md = skill_dir / "SKILL.md"
        skill_md.write_text("""---
name: dir-skill
description: From directory
---
# Body
""")
        skill = Skill.from_directory(str(skill_dir))
        assert skill is not None
        assert skill.name == "dir-skill"


# --- Skill Activator Tests ---


class TestSkillActivator:
    @pytest.fixture
    def activator(self):
        return SkillActivator()

    def test_activate_by_files(self, activator):
        skills = [
            Skill(name="python-expert", description="Python expert", metadata={"paths": ["*.py"]}),
            Skill(name="js-expert", description="JS expert", metadata={"paths": ["*.js"]}),
        ]
        activated = activator.activate(skills, current_files=["main.py", "app.py"])
        assert len(activated) == 1
        assert activated[0].name == "python-expert"

    def test_activate_by_tools(self, activator):
        skills = [
            Skill(name="git-expert", description="Git expert", allowed_tools=["git_commit", "git_status"]),
        ]
        activated = activator.activate(skills, current_tools=["git_commit"])
        assert len(activated) == 1

    def test_activate_by_query(self, activator):
        skills = [
            Skill(name="code-review", description="Review code for quality and security"),
            Skill(name="deploy", description="Deploy to production"),
        ]
        activated = activator.activate(skills, user_query="Can you review my code?")
        assert len(activated) >= 1

    def test_no_duplicate_activation(self, activator):
        skills = [Skill(name="review", description="Review code")]
        activated = activator.activate(skills, user_query="review my code")
        assert len(activated) == 1
        # Activate again — should return empty since already activated
        activated2 = activator.activate(skills, user_query="review code again")
        assert len(activated2) == 0

    def test_deactivate(self, activator):
        skills = [Skill(name="review", description="Review code")]
        activator.activate(skills, user_query="review")
        assert activator.is_active("review") is True
        activator.deactivate("review")
        assert activator.is_active("review") is False

    def test_reset(self, activator):
        skills = [Skill(name="review", description="Review code")]
        activator.activate(skills, user_query="review")
        activator.reset()
        assert activator.is_active("review") is False

    def test_path_matching_suffix(self, activator):
        skills = [Skill(name="python", description="Python", metadata={"paths": ["*.py"]})]
        activated = activator.activate(skills, current_files=["src/main.py", "tests/test_main.py"])
        assert len(activated) == 1


# --- Skill Discovery Tests ---


class TestSkillDiscovery:
    def test_init(self):
        discovery = SkillDiscovery()
        assert len(discovery._skill_dirs) == 3  # .deepagents/skills/, .agents/skills/, skills/

    def test_discover_from_empty_dir(self):
        discovery = SkillDiscovery()
        skills = discovery.discover(root_dir="/tmp/nonexistent_dir_for_test")
        assert isinstance(skills, list)


# --- Shell Injector Tests ---


class TestShellInjector:
    @pytest.fixture
    def injector(self):
        return ShellInjector()

    def test_init(self, injector):
        assert len(injector._cache) == 0

    async def test_inject_no_shell_commands(self, injector):
        skill = Skill(
            name="test",
            description="test",
            body="Just markdown, no shell commands here.",
        )
        result = await injector.inject(skill)
        assert result.body == "Just markdown, no shell commands here."

    async def test_inject_with_command_placeholder(self, injector):
        # The pattern is `!`command`` but in markdown that's tricky.
        # Test that the injector handles content without actual matches.
        skill = Skill(
            name="test",
            description="test",
            body="Run tests with pytest",
        )
        result = await injector.inject(skill)
        assert result.body == "Run tests with pytest"

    def test_clear_cache(self, injector):
        injector._cache["test"] = "output"
        injector.clear_cache()
        assert len(injector._cache) == 0
