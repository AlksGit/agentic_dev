"""Domain skills: the roles find them by their description, and rely on two sections."""
import glob
import json
import os
import re
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def frontmatter(path):
    with open(path, encoding="utf-8") as f:
        text = f.read()
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", text.replace("\r\n", "\n"), re.S)
    meta = dict(re.findall(r"^(\w[\w-]*):\s*(.*)$", m.group(1), re.M))
    return meta, m.group(2)


DOMAIN = [p for p in glob.glob(os.path.join(ROOT, "skills", "*", "SKILL.md"))
          if frontmatter(p)[0].get("description", "").startswith("Domain knowledge")]


class DomainSkills(unittest.TestCase):
    def test_there_are_some(self):
        self.assertGreaterEqual(len(DOMAIN), 11)

    def test_each_has_the_sections_the_roles_read(self):
        for path in DOMAIN:
            meta, body = frontmatter(path)
            self.assertEqual(meta["name"], os.path.basename(os.path.dirname(path)))
            self.assertIn("\n## Demander\n", body, path)  # the PM settles these while framing
            self.assertIn("\n## Refus automatique\n", body, path)  # the reviewer refuses these
            self.assertLess(body.count("\n"), 500, path)

    def test_every_reference_they_name_exists(self):
        for path in DOMAIN:
            _, body = frontmatter(path)
            for ref in re.findall(r"`(references/[\w.-]+\.md)`", body):
                self.assertTrue(os.path.isfile(os.path.join(os.path.dirname(path), ref)),
                                (path, ref))

    def test_the_roles_load_them(self):
        for rel in ("skills/dev/SKILL.md", "skills/pm/SKILL.md", "agents/reviewer.md"):
            with open(os.path.join(ROOT, rel), encoding="utf-8") as f:
                self.assertIn("domain_skills", f.read(), rel)
        meta, _ = frontmatter(os.path.join(ROOT, "agents", "reviewer.md"))
        self.assertIn("Skill", meta["tools"])

    def test_the_template_has_the_setting(self):
        with open(os.path.join(ROOT, "templates", "agentic.json"), encoding="utf-8") as f:
            cfg = json.load(f)
        self.assertEqual((cfg["domain_skills"], cfg["exclusive_checks"]), ([], True))


if __name__ == "__main__":
    unittest.main()
