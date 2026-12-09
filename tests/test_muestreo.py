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

    def test_probabilidades_muy_pequenas(self):
        self.assertEqual(muestreo.longitud_racha(1e-18, 1e-18), 2)
        longitud = muestreo.longitud_racha(math.ulp(0.0), 0.5)
        self.assertIsInstance(longitud, int)
        self.assertGreater(longitud, 1 << 1024)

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


class TestAdaptadorDensidadBeta(unittest.TestCase):
    """Acuerdo issue 02/04, punto 3 — densidad_beta adapta a la fuente común."""

    def test_coincide_con_beta_pdf(self):
        from solar_sim import distribuciones

        for x in (0.0, 0.1, 0.5, 0.9, 1.0, 1.5):
            for alpha, beta in ((2.0, 2.0), (4.0, 2.0), (2.0, 4.0)):
                self.assertAlmostEqual(
                    muestreo.densidad_beta(x, alpha, beta),
                    distribuciones.beta_pdf(x, alpha, beta),
                    places=12,
                )

    def test_rechaza_formas_no_mayores_que_uno(self):
        for alpha, beta in ((1.0, 2.0), (2.0, 1.0), (0.5, 2.0)):
            with self.assertRaises(ValueError):
                muestreo.densidad_beta(0.5, alpha, beta)

    def test_firma_publica(self):
        import inspect

        nombres = list(inspect.signature(muestreo.densidad_beta).parameters)
        self.assertEqual(nombres, ["x", "alpha", "beta"])


SEMILLA_VERIFICACION = 20261202  # acordada en el issue 02 (comentario 7378839787)
N_ACEPTADOS = 100_000
ALPHA_FAMILIAR = 0.01
CASOS_MEDIAS = (
    # nombre, tipo, parametros, (a, b) para la cota de Hoeffding
    ("beta_despejada", "beta", (4.0, 2.0), (0.0, 1.0)),
    ("beta_nublada", "beta", (2.0, 4.0), (0.0, 1.0)),
    ("demanda_simetrica", "normal", (100.0, 10.0, 80.0, 120.0), (80.0, 120.0)),
    ("demanda_asimetrica", "normal", (100.0, 10.0, 90.0, 120.0), (90.0, 120.0)),
)


def tolerancia_hoeffding(a, b, n=N_ACEPTADOS, m=len(CASOS_MEDIAS), alpha=ALPHA_FAMILIAR):
    """epsilon = (b-a) * sqrt(ln(2m/alpha) / (2n)), con cota de la unión."""
    return (b - a) * math.sqrt(math.log(2 * m / alpha) / (2 * n))


def media_teorica(tipo, parametros):
    from solar_sim import deterministico, distribuciones

    if tipo == "beta":
        return distribuciones.beta_mean(*parametros)
    return deterministico.truncated_normal_mean(*parametros)


def muestrear_caso(tipo, parametros, fuente, n=N_ACEPTADOS):
    if tipo == "beta":
        return muestreo.muestrear_beta_muchos(n, *parametros, fuente=fuente)
    mu, sigma, dmin, dmax = parametros
    return muestreo.muestrear_normal_truncada_muchos(n, mu, sigma, dmin, dmax, fuente)


class TestToleranciasHoeffding(unittest.TestCase):
    """Las cotas acordadas, calculadas analíticamente en el issue 02."""

    def test_valores_acordados(self):
        self.assertAlmostEqual(tolerancia_hoeffding(0, 1), 0.005781268, places=9)
        self.assertAlmostEqual(tolerancia_hoeffding(80, 120), 0.231250716, places=8)
        self.assertAlmostEqual(tolerancia_hoeffding(90, 120), 0.173438037, places=8)

    def test_medias_teoricas_acordadas(self):
        self.assertAlmostEqual(media_teorica("beta", (4.0, 2.0)), 2 / 3, places=12)
        self.assertAlmostEqual(media_teorica("beta", (2.0, 4.0)), 1 / 3, places=12)
        self.assertAlmostEqual(
            media_teorica("normal", (100.0, 10.0, 80.0, 120.0)), 100.0, places=9
        )
        self.assertAlmostEqual(
            media_teorica("normal", (100.0, 10.0, 90.0, 120.0)),
            102.29637179091329,
            places=9,
        )


class TestContrasteMediasPCG64(unittest.TestCase):
    """Acuerdo punto 2 — cuatro casos, 100.000 aceptados, solo PCG64."""

    def test_medias_dentro_de_hoeffding(self):
        import numpy as np

        flujos = rng.flujos_pcg64(SEMILLA_VERIFICACION, len(CASOS_MEDIAS))
        for flujo, (nombre, tipo, parametros, (a, b)) in zip(flujos, CASOS_MEDIAS):
            with self.subTest(caso=nombre):
                fuente = lambda f=flujo: float(1.0 - f.random())  # en (0, 1]
                valores, tasa = muestrear_caso(tipo, parametros, fuente)
                self.assertEqual(len(valores), N_ACEPTADOS)
                diferencia = abs(sum(valores) / N_ACEPTADOS - media_teorica(tipo, parametros))
                epsilon = tolerancia_hoeffding(a, b)
                self.assertLessEqual(
                    diferencia, epsilon,
                    f"{nombre}: diferencia={diferencia:.6f} epsilon={epsilon:.6f} tasa={tasa:.4f}",
                )


class TestContrasteMediasLCGDescriptivo(unittest.TestCase):
    """Acuerdo ajuste B — con el LCG solo se reportan diferencias, sin cobertura."""

    def test_reporta_diferencias_sin_afirmar_cobertura(self):
        reporte = {}
        for k, (nombre, tipo, parametros, (a, b)) in enumerate(CASOS_MEDIAS):
            g = rng.GeneradorLCG(semilla=SEMILLA_VERIFICACION + k)
            valores, tasa = muestrear_caso(tipo, parametros, g.uniforme)
            media = sum(valores) / N_ACEPTADOS
            reporte[nombre] = {
                "media": media,
                "teorica": media_teorica(tipo, parametros),
                "diferencia": abs(media - media_teorica(tipo, parametros)),
                "epsilon_hoeffding": tolerancia_hoeffding(a, b),
                "tasa": tasa,
                "uniformes": g.consumo,
            }
        for nombre, fila in reporte.items():
            print(f"[LCG] {nombre}: " + ", ".join(f"{c}={v:.6f}" for c, v in fila.items()))
            self.assertTrue(all(math.isfinite(v) for v in fila.values()))


if __name__ == "__main__":
    unittest.main()
