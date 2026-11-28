"""Repository-level checks: skill frontmatter, manifests, links, bundled code compiles."""
import json
import os
import ast
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILLS = os.path.join(ROOT, "skills")
NAME_RX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")


def skill_dirs():
    return sorted(d for d in os.listdir(SKILLS) if os.path.isdir(os.path.join(SKILLS, d)))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def frontmatter(text):
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text, re.S)
    assert m, "SKILL.md must start with YAML frontmatter delimited by ---"
    fields, key = {}, None
    for line in m.group(1).splitlines():
        if re.match(r"^[A-Za-z_-]+:", line):
            key, _, val = line.partition(":")
            fields[key] = val.strip()
        elif key and line.startswith((" ", "\t")):
            fields[key] += " " + line.strip()
    return fields, m.group(2)


class SkillTests(unittest.TestCase):
    def test_at_least_three_skills(self):
        self.assertGreaterEqual(len(skill_dirs()), 3)

    def test_frontmatter_follows_the_agent_skills_spec(self):
        for d in skill_dirs():
            with self.subTest(skill=d):
                fields, body = frontmatter(read(os.path.join(SKILLS, d, "SKILL.md")))
                self.assertEqual(fields["name"], d, "name must match the directory")
                self.assertRegex(fields["name"], NAME_RX)
                self.assertLessEqual(len(fields["name"]), 64)
                desc = fields["description"]
                self.assertTrue(0 < len(desc) <= 1024, f"description length {len(desc)}")
                self.assertGreater(len(body.splitlines()), 20)
                self.assertLess(len(body.splitlines()), 500, "keep SKILL.md under 500 lines; move detail to references/")

    def test_only_portable_frontmatter_keys(self):
        allowed = {"name", "description", "license", "compatibility", "metadata", "allowed-tools", "author", "version", "standards"}
        for d in skill_dirs():
            fields, _ = frontmatter(read(os.path.join(SKILLS, d, "SKILL.md")))
            for k in fields:
                self.assertIn(k, allowed, f"{d}: non-portable top-level key {k}")

    def test_relative_links_resolve(self):
        link = re.compile(r"\]\(((?!https?://|#|mailto:)[^)\s]+)\)")
        for d in skill_dirs():
            base = os.path.join(SKILLS, d)
            for dp, _, files in os.walk(base):
                for f in files:
                    if f.endswith(".md"):
                        for target in link.findall(read(os.path.join(dp, f))):
                            path = os.path.normpath(os.path.join(dp, target.split("#")[0]))
                            self.assertTrue(os.path.exists(path), f"{os.path.relpath(os.path.join(dp, f), ROOT)} -> {target}")

    def test_every_reference_file_is_linked_from_its_skill(self):
        for d in skill_dirs():
            refs = os.path.join(SKILLS, d, "references")
            if not os.path.isdir(refs):
                continue
            skill_md = read(os.path.join(SKILLS, d, "SKILL.md"))
            for f in os.listdir(refs):
                self.assertTrue(f"references/{f}" in skill_md, f"{d}: references/{f} is not linked from SKILL.md (undiscoverable)")

    def test_bundled_python_compiles(self):
        for dp, _, files in os.walk(SKILLS):
            for f in files:
                if f.endswith(".py"):
                    ast.parse(read(os.path.join(dp, f)), filename=f)

    def test_no_secrets_or_machine_paths_in_shipped_files(self):
        bad = re.compile(r"C:\\Users\\pc|/c/Users/pc|AKIA[0-9A-Z]{16}|BEGIN (RSA )?PRIVATE KEY")
        for base in (SKILLS, os.path.join(ROOT, "docs")):
            for dp, _, files in os.walk(base):
                for f in files:
                    if f.endswith((".md", ".py", ".yml", ".yaml", ".json")):
                        self.assertIsNone(bad.search(read(os.path.join(dp, f))), os.path.join(dp, f))


class AgentTests(unittest.TestCase):
    AGENTS = os.path.join(ROOT, "agents")

    def agent_files(self):
        return sorted(f for f in os.listdir(self.AGENTS) if f.endswith(".md"))

    def test_agents_exist_and_have_valid_frontmatter(self):
        files = self.agent_files()
        self.assertGreaterEqual(len(files), 8)
        for f in files:
            text = read(os.path.join(self.AGENTS, f))
            m = re.match(r"^---\n(.*?)\n---\n(.+)$", text, re.S)
            self.assertIsNotNone(m, f"{f}: frontmatter")
            head = m.group(1)
            name = re.search(r"^name: (\S+)$", head, re.M).group(1)
            self.assertRegex(name, NAME_RX)
            self.assertNotIn(":", name)
            desc = re.search(r"^description: (.+)$", head, re.M).group(1)
            self.assertTrue(desc.startswith('"') and desc.endswith('"'), f"{f}: quote the description (plain YAML breaks on ': ')")
            self.assertIn("tools:", head)
            self.assertIn("Report (mandatory", m.group(2), f"{f}: missing report contract")

    def test_read_only_roles_cannot_edit(self):
        for f in ("drf-security-reviewer.md", "drf-code-reviewer.md", "drf-red-team.md", "drf-qa-verifier.md", "drf-perf-reviewer.md"):
            tools = re.search(r"^tools: (.+)$", read(os.path.join(self.AGENTS, f)), re.M).group(1)
            self.assertNotRegex(tools, r"\b(Edit|Write)\b", f"{f} must stay read-only")

    def test_roles_in_docs_match_shipped_agents(self):
        roles = read(os.path.join(SKILLS, "drf-build", "references", "agent-roles.md"))
        for f in self.agent_files():
            self.assertIn(f[:-3], roles, f"{f} is not documented in agent-roles.md")


class ManifestTests(unittest.TestCase):
    def test_plugin_manifest(self):
        data = json.loads(read(os.path.join(ROOT, ".claude-plugin", "plugin.json")))
        self.assertRegex(data["name"], NAME_RX)
        self.assertRegex(data["version"], r"^\d+\.\d+\.\d+$")
        self.assertFalse(data["name"].startswith(("claude-", "anthropic-")))

    def test_marketplace_manifest(self):
        data = json.loads(read(os.path.join(ROOT, ".claude-plugin", "marketplace.json")))
        plugin = json.loads(read(os.path.join(ROOT, ".claude-plugin", "plugin.json")))
        self.assertIn("name", data)
        self.assertIn("name", data["owner"])
        names = [p["name"] for p in data["plugins"]]
        self.assertIn(plugin["name"], names, "marketplace entry must match plugin.json name")
        for p in data["plugins"]:
            self.assertTrue(p["source"].startswith("./") and ".." not in p["source"])

    def test_versions_agree(self):
        plugin = json.loads(read(os.path.join(ROOT, ".claude-plugin", "plugin.json")))
        changelog = read(os.path.join(ROOT, "CHANGELOG.md"))
        self.assertIn(plugin["version"], changelog)
        for d in skill_dirs():
            fm, _ = frontmatter(read(os.path.join(SKILLS, d, "SKILL.md")))
            self.assertIn(plugin["version"], fm.get("metadata", "") + fm.get("version", ""), f"{d} metadata.version != plugin version")


if __name__ == "__main__":
    unittest.main()
