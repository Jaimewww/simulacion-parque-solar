import copy
import tempfile
import unittest
from pathlib import Path

from solar_sim.configuracion import (
    ConfiguracionPendienteError,
    ErrorConfiguracion,
    cargar_configuracion,
    validar_configuracion,
    validar_para_ejecucion,
)


RAIZ = Path(__file__).resolve().parents[1]
RUTA_PRUEBA = RAIZ / "config" / "prueba" / "balance.json"
RUTA_PILOTO = RAIZ / "config" / "experimento" / "piloto.json"


class ConfiguracionTests(unittest.TestCase):
    def setUp(self):
        self.configuracion = cargar_configuracion(RUTA_PRUEBA)

    def configuracion_con_clima_y_tolerancia(self):
        configuracion = copy.deepcopy(self.configuracion)
        for campo, valor, unidad in (
            ("clima_inicial", "despejado", "categoría"),
            ("tolerancia", 0.0, "kWh"),
        ):
            configuracion[campo] = valor
            configuracion["procedencia"][campo] = {
                "fuente": "Prueba sintética", "unidad": unidad,
                "justificacion": "Verificación de configuración", "estado": "vigente",
            }
        return configuracion

    def test_experimento_exige_clima_inicial_y_tolerancia(self):
        for campo in ("clima_inicial", "tolerancia"):
            with self.subTest(campo=campo):
                configuracion = self.configuracion_con_clima_y_tolerancia()
                configuracion["tipo"] = "experimento"
                del configuracion[campo]
                del configuracion["procedencia"][campo]
                with self.assertRaisesRegex(ErrorConfiguracion, "campo obligatorio") as error:
                    validar_configuracion(configuracion)
                self.assertEqual(error.exception.campo, campo)

    def test_clima_y_tolerancia_validan_valores_y_procedencia(self):
        configuracion = self.configuracion_con_clima_y_tolerancia()
        validar_para_ejecucion(configuracion)
        for campo, valores in (
            ("clima_inicial", ("lluvia", [], True)),
            ("tolerancia", (-0.01, float("inf"), True)),
        ):
            for valor in valores:
                with self.subTest(campo=campo, valor=valor):
                    invalida = copy.deepcopy(configuracion)
                    invalida[campo] = valor
                    with self.assertRaises(ErrorConfiguracion) as error:
                        validar_configuracion(invalida)
                    self.assertEqual(error.exception.campo, campo)
            sin_fuente = copy.deepcopy(configuracion)
            del sin_fuente["procedencia"][campo]
            with self.assertRaises(ErrorConfiguracion) as error:
                validar_configuracion(sin_fuente)
            self.assertEqual(error.exception.campo, f"procedencia.{campo}")

    def test_media_nublada_estrictamente_menor_que_despejada(self):
        for alpha, beta in ((4, 2), (3, 3)):
            with self.subTest(alpha=alpha, beta=beta):
                configuracion = copy.deepcopy(self.configuracion)
                configuracion["regimenes"]["despejado"].update(alpha=3, beta=3)
                configuracion["regimenes"]["nublado"].update(alpha=alpha, beta=beta)
                with self.assertRaisesRegex(ErrorConfiguracion, "media.*menor") as error:
                    validar_configuracion(configuracion)
                self.assertEqual(error.exception.campo, "regimenes.nublado")

    def test_configuracion_sintetica_previa_sin_campos_nuevos_sigue_valida(self):
        configuracion = copy.deepcopy(self.configuracion)
        for campo in ("clima_inicial", "tolerancia"):
            configuracion.pop(campo, None)
            configuracion["procedencia"].pop(campo, None)
        validar_para_ejecucion(configuracion)

    def test_tc01_carga_valores_sinteticos_de_la_tabla_ii(self):
        configuracion = cargar_configuracion(RUTA_PRUEBA)

        self.assertEqual(configuracion["tipo"], "prueba")
        self.assertEqual(configuracion["malla_k"], [0, 100])
        self.assertEqual(configuracion["s0"], 0.50)
        self.assertEqual(configuracion["eta_c"], 0.90)
        self.assertEqual(configuracion["eta_d"], 0.80)
        self.assertEqual(configuracion["g_max"], 200)
        self.assertEqual(configuracion["c_k"], 100)
        self.assertEqual(configuracion["c_ens"], 200)

    def test_semilla_de_verificacion_usa_el_valor_confirmado(self):
        self.assertEqual(self.configuracion["semilla"], 20261202)
        self.assertEqual(
            self.configuracion["procedencia"]["semilla"]["estado"],
            "vigente",
        )

    def test_tc02_rechaza_eficiencia_de_carga_mayor_que_uno(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["eta_c"] = 1.2

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "eta_c")
        self.assertEqual(contexto.exception.rango, "0 < valor <= 1")
        self.assertIn("eta_c", str(contexto.exception))
        self.assertIn("0 < valor <= 1", str(contexto.exception))

    def test_tc03_rechaza_eficiencia_de_descarga_cero(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["eta_d"] = 0

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "eta_d")

    def test_tc04_rechaza_malla_sin_capacidad_cero(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["malla_k"] = [50, 100]

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "malla_k")

    def test_tc05_rechaza_limites_de_demanda_invertidos_o_iguales(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["d_min"] = configuracion["d_max"]

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "d_min")

    def test_tc06_rechaza_probabilidades_fuera_del_intervalo(self):
        for valor in (0, 1.01):
            with self.subTest(valor=valor):
                configuracion = copy.deepcopy(self.configuracion)
                configuracion["regimenes"]["despejado"]["p"] = valor

                with self.assertRaises(ErrorConfiguracion) as contexto:
                    validar_configuracion(configuracion)

                self.assertEqual(
                    contexto.exception.campo, "regimenes.despejado.p"
                )

    def test_tc07_exige_semilla_en_configuracion_experimental(self):
        configuracion = cargar_configuracion(RUTA_PILOTO)
        del configuracion["semilla"]

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "semilla")

    def test_tc08_carga_pendientes_pero_rechaza_la_ejecucion(self):
        configuracion = cargar_configuracion(RUTA_PILOTO)

        with self.assertRaises(ConfiguracionPendienteError) as contexto:
            validar_para_ejecucion(configuracion)

        self.assertIn("g_max", contexto.exception.faltantes)
        self.assertIn("semilla", contexto.exception.faltantes)
        self.assertIn("clima_inicial", contexto.exception.faltantes)
        self.assertIn("tolerancia", contexto.exception.faltantes)
        self.assertIn(
            "regimenes.despejado.alpha", contexto.exception.faltantes
        )

    def test_tc09_rechaza_un_campo_desconocido(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["campo_desconocido"] = 123

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "campo_desconocido")


    def test_rechaza_clave_json_duplicada_en_raiz(self):
        contenido = RUTA_PRUEBA.read_text(encoding="utf-8")
        contenido = contenido.replace(
            '"eta_c": 0.9,', '"eta_c": 0.9, "eta_c": 0.95,', 1
        )

        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "duplicado.json"
            ruta.write_text(contenido, encoding="utf-8")
            with self.assertRaises(ErrorConfiguracion) as contexto:
                cargar_configuracion(ruta)

        self.assertEqual(contexto.exception.campo, "eta_c")

    def test_rechaza_clave_json_duplicada_en_objeto_anidado(self):
        contenido = RUTA_PRUEBA.read_text(encoding="utf-8")
        contenido = contenido.replace(
            '"alpha": 4,', '"alpha": 4, "alpha": 5,', 1
        )

        with tempfile.TemporaryDirectory() as directorio:
            ruta = Path(directorio) / "duplicado_anidado.json"
            ruta.write_text(contenido, encoding="utf-8")
            with self.assertRaises(ErrorConfiguracion) as contexto:
                cargar_configuracion(ruta)

        self.assertEqual(contexto.exception.campo, "alpha")

    def test_rechaza_tipo_con_estructura_invalida(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["tipo"] = []

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "tipo")

    def test_rechaza_numero_demasiado_grande(self):
        configuracion = copy.deepcopy(self.configuracion)
        configuracion["g_max"] = 10**1000

        with self.assertRaises(ErrorConfiguracion) as contexto:
            validar_configuracion(configuracion)

        self.assertEqual(contexto.exception.campo, "g_max")


if __name__ == "__main__":
    unittest.main()
