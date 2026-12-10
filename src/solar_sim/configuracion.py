"""Carga y valida configuraciones declarativas del simulador solar.

Las unidades de cada parámetro se declaran en su entrada de ``procedencia``.
La carga admite valores ``"pendiente"`` únicamente en plantillas de tipo
``experimento``; :func:`validar_para_ejecucion` siempre los rechaza.
"""

import json
import math
from fractions import Fraction
from pathlib import Path


PENDIENTE = "pendiente"
ESTADOS = {"vigente", "pendiente", "descartado"}

CAMPOS_BASE = {
    "tipo",
    "horizonte_dias",
    "malla_k",
    "s0",
    "eta_c",
    "eta_d",
    "g_max",
    "c_k",
    "c_ens",
    "regimenes",
    "mu",
    "sigma",
    "d_min",
    "d_max",
    "replicas",
    "procedencia",
}
CAMPOS_EXPERIMENTO = {"semilla", "clima_inicial", "tolerancia"}
CAMPOS_CONOCIDOS = CAMPOS_BASE | CAMPOS_EXPERIMENTO
CAMPOS_PROCEDENCIA = {"fuente", "unidad", "justificacion", "estado"}
RUTAS_REGIMENES = tuple(
    f"regimenes.{regimen}.{parametro}"
    for regimen in ("despejado", "nublado")
    for parametro in ("alpha", "beta", "p")
)
RUTAS_PARAMETROS = (
    "horizonte_dias",
    "malla_k",
    "s0",
    "eta_c",
    "eta_d",
    "g_max",
    "c_k",
    "c_ens",
    *RUTAS_REGIMENES,
    "mu",
    "sigma",
    "d_min",
    "d_max",
    "replicas",
)


class ErrorConfiguracion(ValueError):
    """Error de configuración con el campo y, cuando aplica, su rango."""

    def __init__(self, campo, mensaje, rango=None):
        self.campo = campo
        self.rango = rango
        detalle = f"{campo}: {mensaje}"
        if rango is not None and rango not in mensaje:
            detalle = f"{detalle} (rango admitido: {rango})"
        super().__init__(detalle)


class ConfiguracionPendienteError(ErrorConfiguracion):
    """La configuración cargó, pero contiene parámetros no ejecutables."""

    def __init__(self, faltantes):
        self.faltantes = tuple(sorted(faltantes))
        super().__init__(
            "ejecucion",
            "parámetros pendientes: " + ", ".join(self.faltantes),
        )


def cargar_configuracion(ruta):
    """Carga un JSON desde ``ruta`` y valida su esquema sin ejecutar nada.

    ``ruta`` puede ser texto o :class:`pathlib.Path`. No aplica valores por
    defecto ni altera el contenido cargado.
    """

    ruta = Path(ruta)
    try:
        with ruta.open(encoding="utf-8") as archivo:
            configuracion = json.load(
                archivo, object_pairs_hook=_objeto_sin_claves_duplicadas
            )
    except json.JSONDecodeError as error:
        raise ErrorConfiguracion(
            str(ruta), f"JSON inválido en línea {error.lineno}, columna {error.colno}"
        ) from error
    except OSError as error:
        raise ErrorConfiguracion(str(ruta), f"no se pudo leer: {error}") from error

    validar_configuracion(configuracion)
    return configuracion


def validar_configuracion(configuracion):
    """Valida tipos, rangos, campos y procedencia de una configuración.

    En una configuración ``experimento`` se permiten marcadores ``pendiente``
    para conservar plantillas incompletas. En una configuración ``prueba`` no.
    """

    if not isinstance(configuracion, dict):
        raise ErrorConfiguracion("configuracion", "debe ser un objeto JSON")
    if "tipo" not in configuracion:
        raise ErrorConfiguracion("tipo", "campo obligatorio")

    tipo = configuracion["tipo"]
    if not isinstance(tipo, str) or tipo not in {"prueba", "experimento"}:
        raise ErrorConfiguracion("tipo", "valor no admitido", "prueba o experimento")

    _validar_campos(
        configuracion,
        obligatorios=CAMPOS_BASE | (CAMPOS_EXPERIMENTO if tipo == "experimento" else set()),
        conocidos=CAMPOS_CONOCIDOS,
    )

    permite_pendientes = tipo == "experimento"
    _validar_parametros(configuracion, permite_pendientes)
    _validar_procedencia(configuracion, permite_pendientes)


def validar_para_ejecucion(configuracion):
    """Rechaza la ejecución si hay valores o procedencias pendientes.

    Retorna ``None`` cuando todos los parámetros son concretos y vigentes.
    """

    validar_configuracion(configuracion)
    rutas = _rutas_presentes(configuracion)
    faltantes = []

    for ruta in rutas:
        valor = _obtener_ruta(configuracion, ruta)
        procedencia = configuracion["procedencia"][ruta]
        if valor == PENDIENTE or procedencia["estado"] == PENDIENTE:
            faltantes.append(ruta)
        elif procedencia["estado"] == "descartado":
            raise ErrorConfiguracion(
                ruta, "un parámetro descartado no puede usarse en una ejecución"
            )

    if faltantes:
        raise ConfiguracionPendienteError(faltantes)


def _validar_parametros(configuracion, permite_pendientes):
    _validar_entero(configuracion, "horizonte_dias", permite_pendientes, lambda x: x > 0, "> 0")
    _validar_malla(configuracion, permite_pendientes)
    _validar_numero(configuracion, "s0", permite_pendientes, lambda x: 0 <= x <= 1, "0 <= valor <= 1")
    _validar_numero(configuracion, "eta_c", permite_pendientes, lambda x: 0 < x <= 1, "0 < valor <= 1")
    _validar_numero(configuracion, "eta_d", permite_pendientes, lambda x: 0 < x <= 1, "0 < valor <= 1")
    _validar_numero(configuracion, "g_max", permite_pendientes, lambda x: x > 0, "> 0")
    _validar_numero(configuracion, "c_k", permite_pendientes, lambda x: x > 0, "> 0")
    _validar_numero(configuracion, "c_ens", permite_pendientes, lambda x: x > 0, "> 0")
    _validar_regimenes(configuracion, permite_pendientes)
    _validar_numero(configuracion, "mu", permite_pendientes, lambda x: True, "número finito")
    _validar_numero(configuracion, "sigma", permite_pendientes, lambda x: x > 0, "> 0")
    _validar_numero(configuracion, "d_min", permite_pendientes, lambda x: x >= 0, ">= 0")
    _validar_numero(configuracion, "d_max", permite_pendientes, lambda x: x >= 0, ">= 0")
    _validar_entero(configuracion, "replicas", permite_pendientes, lambda x: x > 0, "> 0")
    if "semilla" in configuracion:
        _validar_entero(configuracion, "semilla", permite_pendientes, lambda x: True, "entero")

    if "clima_inicial" in configuracion:
        clima = configuracion["clima_inicial"]
        if not _es_pendiente(clima, "clima_inicial", permite_pendientes):
            if not isinstance(clima, str) or clima not in ("despejado", "nublado"):
                raise ErrorConfiguracion("clima_inicial", "régimen no admitido", "despejado o nublado")
    if "tolerancia" in configuracion:
        _validar_numero(configuracion, "tolerancia", permite_pendientes, lambda x: x >= 0, ">= 0 kWh")

    d_min = configuracion["d_min"]
    d_max = configuracion["d_max"]
    if d_min != PENDIENTE and d_max != PENDIENTE and d_min >= d_max:
        raise ErrorConfiguracion("d_min", "debe ser menor que d_max", "0 <= d_min < d_max")


def _validar_malla(configuracion, permite_pendientes):
    campo = "malla_k"
    malla = configuracion[campo]
    if _es_pendiente(malla, campo, permite_pendientes):
        return
    rango = "lista creciente de números no negativos, sin duplicados, que incluye 0"
    if not isinstance(malla, list) or not malla:
        raise ErrorConfiguracion(campo, "debe ser una lista no vacía", rango)
    if any(not _es_numero(valor) or valor < 0 for valor in malla):
        raise ErrorConfiguracion(campo, "contiene un valor inválido", rango)
    if 0 not in malla:
        raise ErrorConfiguracion(campo, "la malla debe incluir K = 0", rango)
    if any(anterior >= actual for anterior, actual in zip(malla, malla[1:])):
        raise ErrorConfiguracion(campo, "debe ser creciente y no tener duplicados", rango)


def _validar_regimenes(configuracion, permite_pendientes):
    regimenes = configuracion["regimenes"]
    if not isinstance(regimenes, dict):
        raise ErrorConfiguracion("regimenes", "debe contener despejado y nublado")
    _validar_campos(
        regimenes,
        obligatorios={"despejado", "nublado"},
        conocidos={"despejado", "nublado"},
        prefijo="regimenes",
    )

    for nombre in ("despejado", "nublado"):
        regimen = regimenes[nombre]
        ruta = f"regimenes.{nombre}"
        if not isinstance(regimen, dict):
            raise ErrorConfiguracion(ruta, "debe ser un objeto")
        _validar_campos(
            regimen,
            obligatorios={"alpha", "beta", "p"},
            conocidos={"alpha", "beta", "p"},
            prefijo=ruta,
        )
        for parametro in ("alpha", "beta"):
            _validar_numero(regimen, parametro, permite_pendientes, lambda x: x > 1, "> 1", prefijo=ruta)
        _validar_numero(regimen, "p", permite_pendientes, lambda x: 0 < x <= 1, "0 < p <= 1", prefijo=ruta)

    ad, bd, an, bn = (
        regimenes[nombre][parametro]
        for nombre in ("despejado", "nublado")
        for parametro in ("alpha", "beta")
    )
    # Comparing alpha / beta is equivalent to comparing Beta means and avoids
    # overflow or rounding to a tie at extreme (but finite) shape parameters.
    if PENDIENTE not in (ad, bd, an, bn) and Fraction(an) / Fraction(bn) >= Fraction(ad) / Fraction(bd):
        raise ErrorConfiguracion("regimenes.nublado", "su media Beta debe ser menor que la despejada")


def _validar_procedencia(configuracion, permite_pendientes):
    procedencia = configuracion["procedencia"]
    if not isinstance(procedencia, dict):
        raise ErrorConfiguracion("procedencia", "debe ser un objeto por parámetro")

    rutas = set(_rutas_presentes(configuracion))
    _validar_campos(
        procedencia,
        obligatorios=rutas,
        conocidos=rutas,
        prefijo="procedencia",
    )

    for ruta in sorted(rutas):
        entrada = procedencia[ruta]
        prefijo = f"procedencia.{ruta}"
        if not isinstance(entrada, dict):
            raise ErrorConfiguracion(prefijo, "debe ser un objeto")
        _validar_campos(
            entrada,
            obligatorios=CAMPOS_PROCEDENCIA,
            conocidos=CAMPOS_PROCEDENCIA,
            prefijo=prefijo,
        )
        for campo in CAMPOS_PROCEDENCIA:
            if not isinstance(entrada[campo], str) or not entrada[campo].strip():
                raise ErrorConfiguracion(f"{prefijo}.{campo}", "debe ser texto no vacío")
        if entrada["estado"] not in ESTADOS:
            raise ErrorConfiguracion(
                f"{prefijo}.estado", "estado no admitido", "vigente, pendiente o descartado"
            )
        if not permite_pendientes and entrada["estado"] == PENDIENTE:
            raise ErrorConfiguracion(
                f"{prefijo}.estado", "una prueba no puede tener procedencia pendiente"
            )
        if _obtener_ruta(configuracion, ruta) == PENDIENTE and entrada["estado"] != PENDIENTE:
            raise ErrorConfiguracion(
                f"{prefijo}.estado", "un valor pendiente debe tener procedencia pendiente"
            )


def _validar_entero(configuracion, campo, permite_pendientes, condicion, rango, prefijo=""):
    valor = configuracion[campo]
    ruta = _unir_ruta(prefijo, campo)
    if _es_pendiente(valor, ruta, permite_pendientes):
        return
    if isinstance(valor, bool) or not isinstance(valor, int) or not condicion(valor):
        raise ErrorConfiguracion(ruta, "entero inválido", rango)


def _validar_numero(configuracion, campo, permite_pendientes, condicion, rango, prefijo=""):
    valor = configuracion[campo]
    ruta = _unir_ruta(prefijo, campo)
    if _es_pendiente(valor, ruta, permite_pendientes):
        return
    if not _es_numero(valor) or not condicion(valor):
        raise ErrorConfiguracion(ruta, "número inválido", rango)


def _es_pendiente(valor, campo, permite_pendientes):
    if valor != PENDIENTE:
        return False
    if not permite_pendientes:
        raise ErrorConfiguracion(campo, "los valores pendientes solo se admiten en experimentos")
    return True


def _es_numero(valor):
    if isinstance(valor, bool) or not isinstance(valor, (int, float)):
        return False
    try:
        return math.isfinite(valor)
    except (TypeError, OverflowError):
        return False


def _objeto_sin_claves_duplicadas(pares):
    """Construye un objeto JSON y rechaza claves repetidas en cualquier nivel."""

    objeto = {}
    for clave, valor in pares:
        if clave in objeto:
            raise ErrorConfiguracion(clave, "clave JSON duplicada")
        objeto[clave] = valor
    return objeto


def _validar_campos(objeto, obligatorios, conocidos, prefijo=""):
    for campo in sorted(objeto.keys() - conocidos):
        raise ErrorConfiguracion(_unir_ruta(prefijo, campo), "campo desconocido")
    for campo in sorted(obligatorios - objeto.keys()):
        raise ErrorConfiguracion(_unir_ruta(prefijo, campo), "campo obligatorio")


def _rutas_presentes(configuracion):
    return (*RUTAS_PARAMETROS, *(campo for campo in sorted(CAMPOS_EXPERIMENTO) if campo in configuracion))


def _obtener_ruta(configuracion, ruta):
    valor = configuracion
    for parte in ruta.split("."):
        valor = valor[parte]
    return valor


def _unir_ruta(prefijo, campo):
    return f"{prefijo}.{campo}" if prefijo else campo
