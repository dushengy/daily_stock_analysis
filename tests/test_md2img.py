# -*- coding: utf-8 -*-
"""Unit tests for src.md2img (Markdown -> PNG conversion with engine fallback)."""
from __future__ import annotations

import os
import subprocess
import sys
import types
import unittest
from unittest.mock import MagicMock, patch


class MarkdownToImageDispatchTestCase(unittest.TestCase):
    """Tests for markdown_to_image engine selection and guards."""

    def test_skips_conversion_when_content_too_long(self):
        from src.md2img import markdown_to_image

        with patch("src.md2img._markdown_to_image_wkhtml") as mock_wkhtml:
            self.assertIsNone(markdown_to_image("x" * 30, max_chars=10))

        mock_wkhtml.assert_not_called()

    @patch("src.md2img._markdown_to_image_wkhtml")
    def test_defaults_to_wkhtml_engine(self, mock_wkhtml):
        from src.md2img import markdown_to_image

        mock_wkhtml.return_value = b"png"
        config = MagicMock()
        config.md2img_engine = "wkhtmltoimage"

        with patch("src.config.get_config", return_value=config):
            self.assertEqual(markdown_to_image("# hi"), b"png")

        mock_wkhtml.assert_called_once_with("# hi")

    @patch("src.md2img._markdown_to_image_m2f")
    def test_selects_m2f_engine(self, mock_m2f):
        from src.md2img import markdown_to_image

        mock_m2f.return_value = b"png"
        config = MagicMock()
        config.md2img_engine = "markdown-to-file"

        with patch("src.config.get_config", return_value=config):
            self.assertEqual(markdown_to_image("# hi"), b"png")

        mock_m2f.assert_called_once_with("# hi")

    @patch("src.md2img._markdown_to_image_wkhtml")
    def test_falls_back_to_wkhtml_when_config_unavailable(self, mock_wkhtml):
        from src.md2img import markdown_to_image

        mock_wkhtml.return_value = b"png"

        with patch("src.config.get_config", side_effect=RuntimeError("no config")):
            self.assertEqual(markdown_to_image("# hi"), b"png")

        mock_wkhtml.assert_called_once()


class MarkdownToImageM2fTestCase(unittest.TestCase):
    """Tests for the markdown-to-file (m2f) backend."""

    def test_returns_none_when_binary_missing(self):
        from src.md2img import _markdown_to_image_m2f

        with patch("src.md2img.shutil.which", return_value=None):
            self.assertIsNone(_markdown_to_image_m2f("# hi"))

    def test_reads_generated_png(self):
        from src.md2img import _markdown_to_image_m2f

        def fake_run(cmd, **kwargs):
            md_path = cmd[1]
            with open(os.path.join(os.path.dirname(md_path), "report.png"), "wb") as f:
                f.write(b"\x89PNG-data")
            return subprocess.CompletedProcess(cmd, 0, b"", b"")

        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", side_effect=fake_run):
            self.assertEqual(_markdown_to_image_m2f("# hi"), b"\x89PNG-data")

    def test_returns_none_on_nonzero_exit(self):
        from src.md2img import _markdown_to_image_m2f

        failed = subprocess.CompletedProcess(["m2f"], 1, b"", b"boom")
        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", return_value=failed):
            self.assertIsNone(_markdown_to_image_m2f("# hi"))

    def test_returns_none_when_png_missing(self):
        from src.md2img import _markdown_to_image_m2f

        ok_without_png = subprocess.CompletedProcess(["m2f"], 0, b"", b"")
        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", return_value=ok_without_png):
            self.assertIsNone(_markdown_to_image_m2f("# hi"))

    def test_returns_none_on_timeout(self):
        from src.md2img import _markdown_to_image_m2f

        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", side_effect=subprocess.TimeoutExpired("m2f", 60)):
            self.assertIsNone(_markdown_to_image_m2f("# hi"))

    def test_returns_none_on_unexpected_error(self):
        from src.md2img import _markdown_to_image_m2f

        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", side_effect=RuntimeError("boom")):
            self.assertIsNone(_markdown_to_image_m2f("# hi"))

    def test_temp_dir_is_removed(self):
        from src.md2img import _markdown_to_image_m2f

        captured = {}

        def fake_run(cmd, **kwargs):
            captured["dir"] = os.path.dirname(cmd[1])
            return subprocess.CompletedProcess(cmd, 1, b"", b"")

        with patch("src.md2img.shutil.which", return_value="/usr/bin/m2f"), \
                patch("src.md2img.subprocess.run", side_effect=fake_run):
            _markdown_to_image_m2f("# hi")

        self.assertFalse(os.path.isdir(captured["dir"]))


class MarkdownToImageWkhtmlTestCase(unittest.TestCase):
    """Tests for the imgkit / wkhtmltoimage backend."""

    def _patch_imgkit(self, imgkit_module):
        return patch.dict(sys.modules, {"imgkit": imgkit_module})

    def test_returns_none_when_imgkit_missing(self):
        from src.md2img import _markdown_to_image_wkhtml

        with patch.dict(sys.modules, {"imgkit": None}):
            self.assertIsNone(_markdown_to_image_wkhtml("# hi"))

    def test_returns_png_bytes(self):
        from src.md2img import _markdown_to_image_wkhtml

        imgkit = types.ModuleType("imgkit")
        imgkit.from_string = MagicMock(return_value=b"\x89PNG")
        with self._patch_imgkit(imgkit):
            self.assertEqual(_markdown_to_image_wkhtml("# hi"), b"\x89PNG")

        html_arg = imgkit.from_string.call_args.args[0]
        self.assertIn("<html", html_arg.lower())
        self.assertEqual(imgkit.from_string.call_args.kwargs["options"]["format"], "png")

    def test_returns_none_on_empty_output(self):
        from src.md2img import _markdown_to_image_wkhtml

        imgkit = types.ModuleType("imgkit")
        imgkit.from_string = MagicMock(return_value=b"")
        with self._patch_imgkit(imgkit):
            self.assertIsNone(_markdown_to_image_wkhtml("# hi"))

    def test_returns_none_when_binary_missing(self):
        from src.md2img import _markdown_to_image_wkhtml

        imgkit = types.ModuleType("imgkit")
        imgkit.from_string = MagicMock(side_effect=OSError("No wkhtmltoimage executable found"))
        with self._patch_imgkit(imgkit):
            self.assertIsNone(_markdown_to_image_wkhtml("# hi"))

    def test_returns_none_on_other_os_error(self):
        from src.md2img import _markdown_to_image_wkhtml

        imgkit = types.ModuleType("imgkit")
        imgkit.from_string = MagicMock(side_effect=OSError("disk full"))
        with self._patch_imgkit(imgkit):
            self.assertIsNone(_markdown_to_image_wkhtml("# hi"))

    def test_returns_none_on_unexpected_error(self):
        from src.md2img import _markdown_to_image_wkhtml

        imgkit = types.ModuleType("imgkit")
        imgkit.from_string = MagicMock(side_effect=RuntimeError("boom"))
        with self._patch_imgkit(imgkit):
            self.assertIsNone(_markdown_to_image_wkhtml("# hi"))


if __name__ == "__main__":
    unittest.main()
