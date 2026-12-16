import unittest

from ui.theme import ThemeManager, FontManager


class ThemeManagerTests(unittest.TestCase):

    def setUp(self):
        self.manager = ThemeManager()

    def test_loads_dark_palette(self):

        colors = self.manager.load_palette("dark")

        self.assertEqual(colors["window"], "#1e1f22")
        self.assertEqual(colors["text"], "#f2f3f5")
        self.assertEqual(colors["accent"], "#5865f2")

    def test_loads_light_palette(self):

        colors = self.manager.load_palette("light")

        self.assertEqual(colors["window"], "#f5f6f8")
        self.assertEqual(colors["text"], "#25272c")

    def test_unknown_theme_defaults_to_dark(self):

        colors = self.manager.load_palette("unknown")

        self.assertEqual(colors["window"], "#1e1f22")

    def test_builds_stylesheet_without_unresolved_tokens(self):

        stylesheet = self.manager.build_stylesheet(
            theme="dark",
            font_size=14,
        )

        self.assertIn("#1e1f22", stylesheet)
        self.assertIn("#f2f3f5", stylesheet)

        self.assertIn("font-size: 14pt;", stylesheet)
        self.assertIn("font-size: 16pt;", stylesheet)
        self.assertIn("font-size: 24pt;", stylesheet)

        self.assertNotIn("ptpt", stylesheet)

        self.assertIn(
            'font-family: "Segoe UI";',
            stylesheet,
        )

        self.assertNotRegex(
            stylesheet,
            r"@[A-Za-z_][A-Za-z0-9_]*@",
        )

    def test_font_size_is_normalized(self):

        self.assertEqual(
            self.manager.normalize_font_size(18),
            18,
        )

        self.assertEqual(
            self.manager.normalize_font_size(5),
            11,
        )

        self.assertEqual(
            self.manager.normalize_font_size(30),
            22,
        )

        self.assertEqual(
            self.manager.normalize_font_size("invalid"),
            14,
        )

    def test_loads_all_component_stylesheets(self):

        for filename in self.manager.STYLE_FILES:
            path = self.manager.styles_dir / filename

            self.assertTrue(
                path.is_file(),
                f"Не найден файл стилей: {filename}",
            )

        stylesheet = self.manager.build_stylesheet()

        self.assertIn("QWidget#LeftSidebar", stylesheet)
        self.assertIn("QWidget#HomePage", stylesheet)
        self.assertIn("QWidget#SearchOverlay", stylesheet)
        self.assertIn("QWidget#ChatPanel", stylesheet)
        self.assertIn("QFrame#MessageBubbleAssistant", stylesheet)
        self.assertIn("QDialog", stylesheet)


class FontManagerTests(unittest.TestCase):

    def test_font_size_normalization(self):

        self.assertEqual(FontManager.normalize_size(18), 18)
        self.assertEqual(FontManager.normalize_size(5), 11)
        self.assertEqual(FontManager.normalize_size(30), 22)
        self.assertEqual(FontManager.normalize_size("invalid"), 14)


if __name__ == "__main__":
    unittest.main()