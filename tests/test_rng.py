"""Pruebas del generador congruencial lineal (LCG), tramos y contraste con PCG64.

Casos TC-01 a TC-05, TC-12 y TC-13 del issue 04.

Cada prueba crea su propio generador: no hay estado global mutable compartido
entre pruebas.
"""

import unittest

from solar_sim import rng


class TestLCGReproducibilidad(unittest.TestCase):
    """TC-01 — Reproducibilidad del LCG."""

    def test_misma_semilla_misma_secuencia(self):
        g1 = rng.GeneradorLCG(semilla=12345)
        g2 = rng.GeneradorLCG(semilla=12345)
        s1 = [g1.uniforme() for _ in range(50)]
        s2 = [g2.uniforme() for _ in range(50)]
        self.assertEqual(s1, s2)

    def test_semillas_distintas_secuencias_distintas(self):
        g1 = rng.GeneradorLCG(semilla=1)
        g2 = rng.GeneradorLCG(semilla=2)
        s1 = [g1.uniforme() for _ in range(50)]
        s2 = [g2.uniforme() for _ in range(50)]
        self.assertNotEqual(s1, s2)


class TestLCGRecurrencia(unittest.TestCase):
    """TC-02 — Recurrencia del LCG para estados inyectados."""

    def test_recurrencia_modulo_m(self):
        m = rng.GeneradorLCG.M
        a = rng.GeneradorLCG.A
        c = rng.GeneradorLCG.C
        for x in [0, 1, 42, 1_000_000, m - 1]:
            esperado = (a * x + c) % m
            self.assertEqual(rng.GeneradorLCG.avanzar_estado(x), esperado)

    def test_estado_evoluciona_con_la_recurrencia(self):
        g = rng.GeneradorLCG(semilla=7)
        estado = g.estado
        g.uniforme()
        self.assertEqual(g.estado, (rng.GeneradorLCG.A * estado + rng.GeneradorLCG.C) % rng.GeneradorLCG.M)

    def test_constantes_y_periodo(self):
        self.assertEqual(rng.GeneradorLCG.M, 2 ** 32)
        self.assertEqual(rng.GeneradorLCG.A, 1_664_525)
        self.assertEqual(rng.GeneradorLCG.C, 1_013_904_223)
        self.assertEqual(rng.GeneradorLCG(semilla=0).periodo, 2 ** 32)


class TestLCGUniformidad(unittest.TestCase):
    """TC-03 — Uniformidad básica. Umbral: |media - 0,5| <= 0,01 con 100.000."""

    def test_rango_y_media(self):
        n = 100_000
        g = rng.GeneradorLCG(semilla=2024)
        valores = [g.uniforme() for _ in range(n)]
        self.assertTrue(all(0.0 < u < 1.0 for u in valores))
        media = sum(valores) / n
        diferencia = abs(media - 0.5)
        # Umbral del issue fijado en 0,01; se registra el valor observado.
        self.assertLessEqual(diferencia, 0.01, f"|media-0,5|={diferencia:.6f}")


class TestLCGPresupuesto(unittest.TestCase):
    """TC-04 — Presupuesto por réplica: consumo auditado y error si se excede."""

    def test_consumo_exacto(self):
        g = rng.GeneradorLCG(semilla=1, presupuesto=10)
        self.assertEqual(g.consumo, 0)
        for i in range(10):
            g.uniforme()
            self.assertEqual(g.consumo, i + 1)
        self.assertEqual(g.restante(), 0)

    def test_exceder_presupuesto_es_error(self):
        g = rng.GeneradorLCG(semilla=1, presupuesto=3)
        g.uniforme()
        g.uniforme()
        g.uniforme()
        with self.assertRaises(rng.PresupuestoExcedido):
            g.uniforme()

    def test_sin_presupuesto_no_limita(self):
        g = rng.GeneradorLCG(semilla=1)
        for _ in range(1000):
            g.uniforme()
        self.assertEqual(g.consumo, 1000)


class TestLCGTramos(unittest.TestCase):
    """TC-05 — Independencia de índices entre tramos de un mismo LCG."""

    def test_tramos_no_comparten_indices(self):
        tramos = rng.asignar_tramos(semilla=99, n_replicas=4, presupuesto=25)
        self.assertEqual(len(tramos), 4)
        secuencias = [[t.uniforme() for _ in range(25)] for t in tramos]
        # Ningún par de tramos produce la misma secuencia.
        for i in range(len(secuencias)):
            for j in range(i + 1, len(secuencias)):
                self.assertNotEqual(secuencias[i], secuencias[j])

    def test_estados_de_extraccion_disjuntos(self):
        tramos = rng.asignar_tramos(semilla=5, n_replicas=3, presupuesto=20)
        estados = []
        for t in tramos:
            vistos = []
            for _ in range(20):
                t.uniforme()
                vistos.append(t.estado)
            estados.append(set(vistos))
        self.assertTrue(estados[0].isdisjoint(estados[1]))
        self.assertTrue(estados[1].isdisjoint(estados[2]))
        self.assertTrue(estados[0].isdisjoint(estados[2]))

    def test_cada_tramo_respeta_su_presupuesto(self):
        tramos = rng.asignar_tramos(semilla=5, n_replicas=2, presupuesto=5)
        for _ in range(5):
            tramos[0].uniforme()
        with self.assertRaises(rng.PresupuestoExcedido):
            tramos[0].uniforme()


class TestLCGSinEstadoGlobal(unittest.TestCase):
    """TC-12 — Sin estado global: corridas intercaladas no se contaminan."""

    def test_corridas_intercaladas(self):
        a = rng.GeneradorLCG(semilla=777)
        esperado = [a.uniforme() for _ in range(20)]

        b = rng.GeneradorLCG(semilla=777)
        otro = rng.GeneradorLCG(semilla=111)
        observado = []
        for _ in range(20):
            observado.append(b.uniforme())
            otro.uniforme()  # llamada intercalada que no debe afectar a b
        self.assertEqual(esperado, observado)


class TestContrastePCG64(unittest.TestCase):
    """TC-13 — Contraste con PCG64 vía SeedSequence.spawn."""

    def test_flujos_distintos_entre_replicas(self):
        flujos = rng.flujos_pcg64(semilla=2024, n_replicas=3)
        muestras = [[f.random() for _ in range(100)] for f in flujos]
        self.assertNotEqual(muestras[0], muestras[1])
        self.assertNotEqual(muestras[1], muestras[2])

    def test_semilla_negativa_reproducible_y_separada(self):
        def muestras(semilla):
            flujos = rng.flujos_pcg64(semilla, n_replicas=2)
            return [flujo.random(8).tolist() for flujo in flujos]

        negativas = muestras(-1)
        self.assertEqual(len(negativas), 2)
        self.assertEqual(negativas, muestras(-1))
        self.assertNotEqual(negativas[0], negativas[1])
        self.assertNotEqual(negativas, muestras(1))

    def test_semilla_no_negativa_conserva_secuencia_numpy(self):
        import numpy as np

        hijos = np.random.SeedSequence(2024).spawn(2)
        esperados = [np.random.Generator(np.random.PCG64(hijo)) for hijo in hijos]
        observados = rng.flujos_pcg64(2024, n_replicas=2)
        self.assertEqual(
            [flujo.random(8).tolist() for flujo in observados],
            [flujo.random(8).tolist() for flujo in esperados],
        )

    def test_contraste_reporta_diferencias(self):
        reporte = rng.contraste_pcg64(semilla=2024, n_muestras=20_000)
        self.assertIn("lcg", reporte)
        self.assertIn("pcg64", reporte)
        self.assertIn("diferencias", reporte)
        # Las diferencias se documentan, no solo un «coincide».
        self.assertIn("media", reporte["diferencias"])
        self.assertIsInstance(reporte["diferencias"]["media"], float)


class TestReferenciaDeterministicaSinConsumo(unittest.TestCase):
    """Acuerdo issue 02/04, punto 4 — la referencia no consume el LCG."""

    @staticmethod
    def _referencia():
        from solar_sim import deterministico

        irradiancia = deterministico.mean_irradiance(
            clear_alpha=4.0, clear_beta=2.0, cloudy_alpha=2.0, cloudy_beta=4.0,
            clear_end_probability=0.25, cloudy_end_probability=0.50,
        )
        generacion = deterministico.deterministic_generation(180.0, irradiancia)
        demanda = deterministico.truncated_normal_mean(100.0, 10.0, 80.0, 120.0)
        trayectoria = deterministico.deterministic_trajectory(
            generacion, demanda, horizon_days=30, capacity_kwh=100.0,
            initial_charge_fraction=0.5, charge_efficiency=0.9,
            discharge_efficiency=0.8, outage_tolerance_kwh=0.0,
            investment_usd_per_kwh=1.0, penalty_usd_per_kwh=1.0,
        )
        ens = deterministico.analytical_unserved_energy(
            generacion, demanda, horizon_days=30, capacity_kwh=100.0,
            initial_charge_fraction=0.5, discharge_efficiency=0.8,
        )
        return generacion, demanda, trayectoria, ens

    def test_consumo_y_estado_no_cambian(self):
        g = rng.GeneradorLCG(semilla=20261202, presupuesto=1_000)
        g.uniformes(10)
        consumo, estado, restante = g.consumo, g.estado, g.restante
        self._referencia()
        self.assertEqual(
            (g.consumo, g.estado, g.restante), (consumo, estado, restante)
        )

    def test_secuencia_identica_con_y_sin_referencia_intercalada(self):
        solo = rng.GeneradorLCG(semilla=20261202)
        esperado = [solo.uniforme() for _ in range(20)]

        mezclado = rng.GeneradorLCG(semilla=20261202)
        observado = []
        for _ in range(20):
            observado.append(mezclado.uniforme())
            self._referencia()
        self.assertEqual(esperado, observado)
        self.assertEqual(mezclado.consumo, 20)

    def test_resultado_repetible(self):
        g = rng.GeneradorLCG(semilla=1)
        primera = self._referencia()
        g.uniforme()
        segunda = self._referencia()
        self.assertEqual(primera[0], segunda[0])
        self.assertEqual(primera[1], segunda[1])
        self.assertEqual(primera[3], segunda[3])
        self.assertEqual(primera[2], segunda[2])


if __name__ == "__main__":
    unittest.main()
