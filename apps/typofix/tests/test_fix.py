import unittest

from hypede_typofix import fix

INSTALLED = {"fastfetch", "firefox", "fish", "ls", "lsblk", "cd", "git", "grep", "gzip", "pacman",
             "python3", "python", "sudo", "nano", "htop", "mkdir", "make", "cat", "clear"}


class Distance(unittest.TestCase):
    def test_distance(self):
        self.assertEqual(fix.distance("tastgrtch", "fastfetch"), 3)
        self.assertEqual(fix.distance("gti", "git"), 1)
        self.assertEqual(fix.distance("same", "same"), 0)
        self.assertEqual(fix.distance("", "abc"), 3)


class Suggest(unittest.TestCase):
    def test_examples(self):
        self.assertEqual(fix.suggest("tastgrtch", INSTALLED), "fastfetch")
        self.assertEqual(fix.suggest("fastfecth", INSTALLED), "fastfetch")
        self.assertEqual(fix.suggest("gti", INSTALLED), "git")
        self.assertEqual(fix.suggest("pacamn", INSTALLED), "pacman")
        self.assertEqual(fix.suggest("sl", INSTALLED), "ls")
        self.assertEqual(fix.suggest("mkdri", INSTALLED), "mkdir")
        self.assertEqual(fix.suggest("claer", INSTALLED), "clear")

    def test_no_wild_guesses(self):
        self.assertIsNone(fix.suggest("x", INSTALLED))
        self.assertIsNone(fix.suggest("qwertyuiop", INSTALLED))
        self.assertIsNone(fix.suggest("fastfetch", INSTALLED))

    def test_popular_wins_ties(self):
        self.assertEqual(fix.suggest("gerp", INSTALLED), "grep")


class Main(unittest.TestCase):
    def setUp(self):
        self.orig = (fix.mode, fix.path_commands, fix.ask)
        fix.path_commands = lambda: set(INSTALLED)

    def tearDown(self):
        fix.mode, fix.path_commands, fix.ask = self.orig

    def run_main(self, argv, how="ask", answer=True):
        fix.mode = lambda: how
        fix.ask = lambda question, default: answer
        import contextlib
        import io
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = fix.main(argv)
        return code, out.getvalue().strip()

    def test_fix_with_args(self):
        self.assertEqual(self.run_main(["gti", "status", "a b"]), (0, "git status 'a b'"))

    def test_declined(self):
        self.assertEqual(self.run_main(["gti"], answer=False), (127, ""))

    def test_auto_and_off(self):
        self.assertEqual(self.run_main(["tastgrtch"], how="auto", answer=False), (0, "fastfetch"))
        self.assertEqual(self.run_main(["tastgrtch"], how="off"), (127, ""))

    def test_offer_install(self):
        self.assertEqual(self.run_main(["btop"]), (0, "sudo pacman -S --needed btop"))
        self.assertEqual(self.run_main(["nvim"], answer=False), (127, ""))

    def test_unknown(self):
        self.assertEqual(self.run_main(["qwertyuiop"]), (127, ""))


if __name__ == "__main__":
    unittest.main()
