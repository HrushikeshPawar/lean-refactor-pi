"""Editing by code applies after the first whole-draft compile, not instead of it."""

import unittest

from arena import text


class CodeModeEditGuidanceTests(unittest.TestCase):
    def test_editing_follows_the_first_whole_draft_compile(self):
        ideas = text.render("packet/code-mode.ideas")
        self.assertIn(
            "After the first compile of two or three complete proofs with different structures, edit instead of retyping:",
            ideas,
        )
        self.assertIn('const r = await tools.read({node: "n7", view: "source"})', ideas)
        self.assertIn("Without `base`, drafts are filed under the last node the program read.", ideas)
        self.assertNotIn("- Edit instead of retyping:", ideas)


if __name__ == "__main__":
    unittest.main()
