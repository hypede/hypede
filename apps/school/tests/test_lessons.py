import os
import tempfile
import unittest

from hypede_school import lessons


class Content(unittest.TestCase):
    """Уроки на всех языках совпадают с английскими по устройству и без ошибок."""

    def setUp(self):
        self.en = lessons.load("en")
        self.others = [lessons.load(lang) for lang in ("ru", "uk", "de")]

    def test_same_structure(self):
        for other in self.others:
            self.assertEqual([l["id"] for l in other], [l["id"] for l in self.en])
            for a, b in zip(other, self.en):
                self.assertEqual([s["type"] for s in a["steps"]], [s["type"] for s in b["steps"]], a["id"])

    def test_steps_are_valid(self):
        for lang in (self.en, *self.others):
            ids = set()
            for lesson in lang:
                self.assertNotIn(lesson["id"], ids)
                ids.add(lesson["id"])
                for key in ("title", "summary", "icon", "steps"):
                    self.assertTrue(lesson.get(key), (lesson["id"], key))
                for step in lesson["steps"]:
                    self.assertIn(step["type"], lessons.STEP_TYPES)
                    if step["type"] == "task":
                        self.assertTrue(step["answers"] and step["prompt"] and step["hint"])
                    if step["type"] == "quiz":
                        self.assertTrue(0 <= step["answer"] < len(step["options"]))
                    if step["type"] == "command":
                        self.assertTrue(step["command"] and step["explain"])

    def test_answers_match(self):
        for other in self.others:
            for lesson, en in zip(other, self.en):
                for a, b in zip(lesson["steps"], en["steps"]):
                    for key in ("answer", "answers"):
                        self.assertEqual(a.get(key), b.get(key), lesson["id"])


class Checking(unittest.TestCase):
    def test_check(self):
        self.assertTrue(lessons.check("  ls   -la ", ["ls -la"]))
        self.assertTrue(lessons.check("$ pwd", ["pwd"]))
        self.assertTrue(lessons.check("grep 'error' log.txt", ['grep "error" log.txt']))
        self.assertFalse(lessons.check("", ["pwd"]))
        self.assertFalse(lessons.check("cd", ["cd .."]))

    def test_language(self):
        old = {k: os.environ.get(k) for k in ("LANGUAGE", "LC_ALL", "LC_MESSAGES", "LANG")}
        try:
            for k in old:
                os.environ.pop(k, None)
            os.environ["LANG"] = "uk_UA.UTF-8"
            self.assertEqual(lessons.language(), "uk")
            os.environ["LANG"] = "be_BY.UTF-8"
            self.assertEqual(lessons.language(), "ru")
            os.environ["LANG"] = "fr_FR.UTF-8"
            self.assertEqual(lessons.language(), "en")
            os.environ["LANGUAGE"] = "en_US"
            self.assertEqual(lessons.language(), "en")
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v


class Saving(unittest.TestCase):
    def test_progress_round_trip(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "school.json")
            p = lessons.Progress(path)
            p.set_step("folders", 3)
            p.finish("terminal")
            q = lessons.Progress(path)
            self.assertEqual(q.done, {"terminal"})
            self.assertEqual(q.step("folders"), 3)
            q.finish("folders")
            self.assertEqual(lessons.Progress(path).step("folders"), 0)


if __name__ == "__main__":
    unittest.main()
