"""Pruebas de los muestreadores y del arnés de diagnóstico.

Casos TC-06 a TC-11 del issue 04. Los muestreadores reciben la fuente uniforme
de forma explícita, por lo que los casos con valores inyectados son
determinísticos.
"""

import math
import unittest

from solar_sim import muestreo, rng


def fuente_lista(valores):
    """Fuente uniforme inyectable: devuelve los valores en orden.

    Lanza ``StopIteration`` si se consume de más, de modo que una prueba que
    pida más uniformes de las previstas falla de forma visible.
    """
    it = iter(valores)

    def siguiente():
        return next(it)

    return siguiente


class TestTransformadaInversa(unittest.TestCase):
    """TC-06 y TC-07 — Duración de racha por transformada inversa."""

    def test_casos_inyectados(self):
        # p=0,50, U=0,90 -> L=4
        self.assertEqual(muestreo.longitud_racha(p=0.50, u=0.90), 4)
        # p=1 -> L=1 (racha de un día)
        self.assertEqual(muestreo.longitud_racha(p=1.0, u=0.5), 1)
        # p=0,25, U=0,50 -> L=3
        self.assertEqual(muestreo.longitud_racha(p=0.25, u=0.50), 3)

    def test_muestrear_racha_consume_una_uniforme(self):
        fuente = fuente_lista([0.90])
        self.assertEqual(muestreo.muestrear_racha(p=0.50, fuente=fuente), 4)

    def test_media_cercana_a_inverso_de_p(self):
        n = 100_000
        p = 0.25
        g = rng.GeneradorLCG(semilla=31)
        valores = [muestreo.muestrear_racha(p=p, fuente=g.uniforme) for _ in range(n)]
        media = sum(valores) / n
        esperado = 1.0 / p  # = 4
        diferencia = abs(media - esperado)
        # Umbral del issue; se registra la diferencia observada.
        self.assertLessEqual(diferencia, 0.1, f"media={media:.4f} esperado={esperado}")


class TestBeta(unittest.TestCase):
    """TC-08 y TC-09 — Beta por aceptación-rechazo."""

    def test_aceptacion_determinista(self):
        alpha, beta = 2.0, 2.0
        # Con alpha=beta=2: fBeta(x)/M = 4 x (1-x).
        # x=0,5 -> ratio=1,0 ; V=0,9 <= 1,0 -> acepta
        self.assertTrue(muestreo.acepta_beta(x=0.5, v=0.9, alpha=alpha, beta=beta))
        # x=0,1 -> ratio=0,36 ; V=0,5 <= 0,36 -> rechaza
        self.assertFalse(muestreo.acepta_beta(x=0.1, v=0.5, alpha=alpha, beta=beta))

    def test_sampler_toma_primer_aceptado(self):
        alpha, beta = 2.0, 2.0
        # Pares (x, V): (0,1;0,5) rechaza, (0,5;0,9) acepta -> devuelve 0,5
        fuente = fuente_lista([0.1, 0.5, 0.5, 0.9])
        valor = muestreo.muestrear_beta(alpha, beta, fuente=fuente)
        self.assertEqual(valor, 0.5)

    def test_cota_en_la_moda(self):
        alpha, beta = 4.0, 2.0
        moda = (alpha - 1) / (alpha + beta - 2)
        m = muestreo.cota_beta(alpha, beta)
        self.assertAlmostEqual(m, muestreo.densidad_beta(moda, alpha, beta), places=12)

    def test_rango_media_y_tasa(self):
        alpha, beta = 2.0, 2.0
        n = 50_000
        g = rng.GeneradorLCG(semilla=55)
        valores, tasa = muestreo.muestrear_beta_muchos(n, alpha, beta, fuente=g.uniforme)
        self.assertEqual(len(valores), n)
        self.assertTrue(all(0.0 < v < 1.0 for v in valores))
        media = sum(valores) / n
        self.assertLessEqual(abs(media - 0.5), 0.01, f"media beta={media:.4f}")
        # Tasa de aceptación teórica para alpha=beta=2 es 2/3 ~ 0,667.
        self.assertTrue(0.0 < tasa <= 1.0)
        self.assertLessEqual(abs(tasa - 2.0 / 3.0), 0.02, f"tasa={tasa:.4f}")


class TestNormalTruncada(unittest.TestCase):
    """TC-10 — Normal truncada por rechazo de propuestas."""

    def test_rechazo_de_propuestas_inyectadas(self):
        propuestas = fuente_lista([130.0, 95.0])
        valor, intentos = muestreo.muestrear_normal_truncada_propuestas(
            dmin=80.0, dmax=120.0, propuestas=propuestas
        )
        self.assertEqual(valor, 95.0)
        self.assertEqual(intentos, 2)

    def test_salidas_en_el_intervalo_y_media(self):
        mu, sigma = 100.0, 10.0
        dmin, dmax = 80.0, 120.0
        n = 50_000
        g = rng.GeneradorLCG(semilla=909)
        valores, tasa = muestreo.muestrear_normal_truncada_muchos(
            n, mu, sigma, dmin, dmax, fuente=g.uniforme
        )
        self.assertTrue(all(dmin <= v <= dmax for v in valores))
        media = sum(valores) / n
        # Truncamiento simétrico alrededor de mu=100.
        self.assertLessEqual(abs(media - 100.0), 0.3, f"media={media:.4f}")
        self.assertTrue(0.0 < tasa <= 1.0)


class TestDiagnostico(unittest.TestCase):
    """TC-11 — Arnés de diagnóstico de calidad."""

    def test_cuatro_medidas(self):
        g = rng.GeneradorLCG(semilla=2024)
        valores = [g.uniforme() for _ in range(50_000)]
        d = muestreo.diagnostico_uniforme(valores, bins=10)
        self.assertIn("media", d)
        self.assertIn("chi2", d)
        self.assertIn("gl", d)
        self.assertIn("histograma", d)
        self.assertIn("correlacion_pares", d)
        self.assertIn("autocorrelacion_lag1", d)
        self.assertEqual(len(d["histograma"]), 10)
        self.assertEqual(sum(d["histograma"]), 50_000)
        self.assertEqual(d["gl"], 9)
        # Valores plausibles para una fuente razonablemente uniforme.
        self.assertLessEqual(abs(d["media"] - 0.5), 0.01)
        self.assertLessEqual(abs(d["autocorrelacion_lag1"]), 0.05)
        self.assertFalse(math.isnan(d["chi2"]))


if __name__ == "__main__":
    unittest.main()
