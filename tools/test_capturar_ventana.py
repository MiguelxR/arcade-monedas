"""Tests de tools/capturar.py que abren una ventana. Aparte, para que check.py reparta el tiempo."""

import os
import unittest

import test_capturar


class WindowTest(test_capturar.CaptureCase):
    def test_rejects_a_preparation_with_errors(self):
        self.assertIn("Parse Error", self.capture("escena.visible ="))
        # Al dibujar, Godot sigue tras este error y termina con código 0.
        self.assertIn("Nonexistent function 'missing'",
                      self.capture("escena.missing()", headless=os.name != "nt"))

    @unittest.skipUnless(os.name == "nt", "El CI no tiene pantalla")
    def test_saves_what_the_scene_draws(self):
        self.capture(headless=False)
        self.assertTrue(self.output.read_bytes().startswith(b"\x89PNG"))

    @unittest.skipUnless(os.name == "nt", "El CI no tiene pantalla")
    def test_rejects_an_empty_image(self):
        self.assertIn("un solo color", self.capture("escena.hide()", headless=False))


if __name__ == "__main__":
    unittest.main()
