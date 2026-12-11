"""Pruebas del diagnóstico completo del LCG frente a PCG64 (issue #7).

Cubren: veredicto χ² con valor crítico, diagnóstico en varias semillas,
adaptador de PCG64 a la fuente uniforme de los muestreadores y medición del
consumo de uniformes de una réplica.
"""

import math
import unittest

from solar_sim import diagnostico, muestreo, rng


def fuente_lista(valores):
    iterador = iter(valores)
    return lambda: next(iterador)


class GeneradorFalso:
    """Imita `numpy.random.Generator.random()` con valores fijos."""

    def __init__(self, valores):
        self._valores = iter(valores)

    def random(self):
        return next(self._valores)


class TestVeredictoChi2(unittest.TestCase):
    def test_valor_critico_9_gl(self):
        veredicto = diagnostico.veredicto_chi2(12.96, gl=9)
        self.assertAlmostEqual(veredicto["critico"], 16.919, places=3)
        self.assertEqual(veredicto["alfa"], 0.05)
        self.assertFalse(veredicto["rechaza_uniformidad"])

    def test_chi2_sobre_el_critico_rechaza(self):
        self.assertTrue(diagnostico.veredicto_chi2(20.0, gl=9)["rechaza_uniformidad"])

    def test_combinacion_no_tabulada_es_error(self):
        with self.assertRaises(ValueError):
            diagnostico.veredicto_chi2(5.0, gl=4)


class TestDiagnosticoMultisemilla(unittest.TestCase):
    def setUp(self):
        self.informe = diagnostico.diagnostico_multisemilla([11, 12], n_muestras=20_000)

    def test_una_entrada_por_semilla_con_ambos_generadores(self):
        entradas = self.informe["semillas"]
        self.assertEqual([e["semilla"] for e in entradas], [11, 12])
        for entrada in entradas:
            for generador in ("lcg", "pcg64"):
                d = entrada[generador]
                for clave in ("media", "chi2", "gl", "correlacion_pares",
                              "autocorrelacion_lag1", "veredicto"):
                    self.assertIn(clave, d)
                self.assertEqual(d["n"], 20_000)

    def test_semillas_distintas_dan_muestras_distintas(self):
        a, b = self.informe["semillas"]
        self.assertNotEqual(a["lcg"]["media"], b["lcg"]["media"])
        self.assertNotEqual(a["pcg64"]["media"], b["pcg64"]["media"])

    def test_resumen_cuenta_rechazos_y_compara_autocorrelaciones(self):
        resumen = self.informe["resumen"]
        rechazos = sum(e["lcg"]["veredicto"]["rechaza_uniformidad"]
                       for e in self.informe["semillas"])
        self.assertEqual(resumen["rechazos_lcg"], rechazos)
        maximo = max(abs(e["lcg"]["autocorrelacion_lag1"]) for e in self.informe["semillas"])
        self.assertEqual(resumen["max_abs_autocorrelacion_lcg"], maximo)
        self.assertIn("max_abs_autocorrelacion_pcg64", resumen)

    def test_reproducible(self):
        otro = diagnostico.diagnostico_multisemilla([11, 12], n_muestras=20_000)
        self.assertEqual(otro, self.informe)

    def test_sin_semillas_es_error(self):
        with self.assertRaises(ValueError):
            diagnostico.diagnostico_multisemilla([], n_muestras=100)


class TestFuentePCG64(unittest.TestCase):
    def test_descarta_cero_para_quedar_en_intervalo_abierto(self):
        fuente = rng.fuente_pcg64(GeneradorFalso([0.0, 0.3]))
        self.assertEqual(fuente(), 0.3)

    def test_alimenta_los_mismos_muestreadores(self):
        flujo = rng.flujos_pcg64(20261202, 1)[0]
        fuente = rng.fuente_pcg64(flujo)
        valores, tasa = muestreo.muestrear_beta_muchos(2_000, 4, 2, fuente)
        self.assertTrue(all(0 < x < 1 for x in valores))
        self.assertGreater(tasa, 0)

    def test_reproducible_con_la_misma_semilla(self):
        a = rng.fuente_pcg64(rng.flujos_pcg64(7, 1)[0])
        b = rng.fuente_pcg64(rng.flujos_pcg64(7, 1)[0])
        self.assertEqual([a() for _ in range(5)], [b() for _ in range(5)])


REGIMENES_P1 = {
    "despejado": {"alpha": 4, "beta": 2, "p": 1.0},
    "nublado": {"alpha": 2, "beta": 4, "p": 1.0},
}


class TestConsumoReplica(unittest.TestCase):
    def test_caso_inyectado_cuatro_uniformes_por_dia(self):
        # p = 1: las rachas no consumen uniformes. Cada día: Beta (x = moda,
        # V = 0,5, aceptada) y una propuesta Box-Muller con z ≈ 0 (aceptada).
        dia_despejado = [0.75, 0.5, 0.9, 0.25]
        dia_nublado = [0.25, 0.5, 0.9, 0.25]
        fuente = fuente_lista(dia_despejado + dia_nublado + dia_despejado)
        consumo = diagnostico.consumo_replica(
            fuente, dias=3, regimenes=REGIMENES_P1, clima_inicial="despejado",
            mu=100, sigma=10, dmin=80, dmax=120,
        )
        self.assertEqual(consumo["uniformes"], 12)
        self.assertEqual(consumo["dias"], 3)
        self.assertEqual(consumo["rachas"], 3)
        self.assertEqual(consumo["intentos_beta"], 3)
        self.assertEqual(consumo["intentos_normal"], 3)

    def test_con_lcg_coincide_con_el_consumo_auditado(self):
        generador = rng.GeneradorLCG(semilla=2024)
        regimenes = {
            "despejado": {"alpha": 4, "beta": 2, "p": 0.25},
            "nublado": {"alpha": 2, "beta": 4, "p": 0.5},
        }
        consumo = diagnostico.consumo_replica(
            generador.uniforme, dias=365, regimenes=regimenes,
            clima_inicial="despejado", mu=100, sigma=10, dmin=80, dmax=120,
        )
        self.assertEqual(consumo["uniformes"], generador.consumo)
        self.assertEqual(consumo["dias"], 365)

    def test_clima_inicial_desconocido_es_error(self):
        with self.assertRaises(ValueError):
            diagnostico.consumo_replica(
                fuente_lista([]), dias=1, regimenes=REGIMENES_P1,
                clima_inicial="lluvioso", mu=100, sigma=10, dmin=80, dmax=120,
            )


class TestTasasTeoricas(unittest.TestCase):
    def test_beta_es_inversa_de_la_cota(self):
        self.assertAlmostEqual(
            diagnostico.tasa_teorica_beta(4, 2), 1 / muestreo.cota_beta(4, 2), places=12
        )
        self.assertAlmostEqual(diagnostico.tasa_teorica_beta(4, 2), 0.474074, places=6)

    def test_normal_truncada_simetrica_en_dos_sigmas(self):
        self.assertAlmostEqual(
            diagnostico.tasa_teorica_normal(100, 10, 80, 120), 0.954500, places=6
        )

    def test_normal_truncada_en_la_cola_superior(self):
        # Q(9) - Q(10) con Q la cola superior de la Normal estándar: ambas CDF
        # redondean a 1, pero la probabilidad es ≈ 1,13e-19 (revisión PR #11).
        esperado = 1.1285884059538407e-19 - 7.619853024160527e-24
        obtenido = diagnostico.tasa_teorica_normal(0, 1, 9, 10)
        self.assertAlmostEqual(obtenido / esperado, 1.0, places=9)

    def test_normal_truncada_en_la_cola_inferior(self):
        esperado = 1.1285884059538407e-19 - 7.619853024160527e-24
        obtenido = diagnostico.tasa_teorica_normal(0, 1, -10, -9)
        self.assertAlmostEqual(obtenido / esperado, 1.0, places=9)

    def test_uniformes_esperadas_en_la_cola_es_finito(self):
        regimenes = {"despejado": {"alpha": 4, "beta": 2, "p": 1.0},
                     "nublado": {"alpha": 2, "beta": 4, "p": 1.0}}
        esperado = diagnostico.uniformes_esperadas_por_dia(regimenes, 0, 1, 9, 10)
        self.assertTrue(math.isfinite(esperado))
        self.assertAlmostEqual(esperado / (2 / 1.1285122074235991e-19), 1.0, places=6)

    def test_probabilidad_nula_es_error_explicito(self):
        regimenes = {"despejado": {"alpha": 4, "beta": 2, "p": 1.0},
                     "nublado": {"alpha": 2, "beta": 4, "p": 1.0}}
        with self.assertRaises(ValueError):
            diagnostico.uniformes_esperadas_por_dia(regimenes, 0, 1, 100, 101)

    def test_uniformes_esperadas_por_dia(self):
        regimenes = {
            "despejado": {"alpha": 4, "beta": 2, "p": 0.25},
            "nublado": {"alpha": 2, "beta": 4, "p": 0.5},
        }
        esperado = diagnostico.uniformes_esperadas_por_dia(regimenes, 100, 10, 80, 120)
        # w = (2/3, 1/3); Beta: 2/tasa por régimen; normal: 2/0,9545;
        # rachas: 2 por ciclo de 4 + 2 = 6 días.
        beta = 2 / 0.4740740740740741
        manual = beta + 2 / 0.9544997361036416 + 2 / 6
        self.assertAlmostEqual(esperado, manual, places=9)


if __name__ == "__main__":
    unittest.main()
