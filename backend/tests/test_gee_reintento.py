"""Prueba: si Earth Engine no se pudo iniciar al arrancar (la Orange Pi arranco sin internet tras un corte de luz),
la API vuelve a intentarlo sola en la siguiente consulta, sin reiniciar el contenedor. No necesita llave ni red.

Correr desde backend/:  python tests/test_gee_reintento.py
"""
import os
import sys
from unittest import mock

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "src"))
sys.path.insert(0, RAIZ)
sys.modules["ee"] = mock.MagicMock()  # Earth Engine simulado
os.environ.pop("SUPABASE_URL", None)
os.environ.pop("SUPABASE_SERVICE_KEY", None)

from fastapi.testclient import TestClient  # noqa: E402
from api import main as api  # noqa: E402

estado = {"internet": False, "intentos": 0}


def init_simulado(_llave):
    estado["intentos"] += 1
    if not estado["internet"]:
        raise ConnectionError("Failed to resolve 'oauth2.googleapis.com'")


def main():
    ok = True
    with mock.patch.object(api.pe, "init_ee", init_simulado):
        with TestClient(api.app) as cli:
            s1 = cli.get("/salud").json()["gee"]                      # arranco sin internet
            r1 = cli.post("/analizar/punto", json={"lat": 1.0, "lon": -77.0}).status_code
            ok &= (s1 is False and r1 == 503)
            print(f"1. Arranque sin internet: gee={s1}, consulta -> {r1} (esperado False, 503)")

            estado["internet"] = True                                 # vuelve el internet
            n = estado["intentos"]
            s2 = cli.get("/salud").json()["gee"]
            ok &= (s2 is False and estado["intentos"] == n)
            print(f"2. Antes de {api.GEE_REINTENTO_S} s no reintenta: gee={s2}, intentos extra={estado['intentos'] - n}")

            api._gee_ultimo_intento -= api.GEE_REINTENTO_S            # pasan 30 s
            s3 = cli.get("/salud").json()["gee"]
            ok &= (s3 is True and api.GEE_ERROR is None)
            print(f"3. Pasados {api.GEE_REINTENTO_S} s se recupera solo: gee={s3}")

            n = estado["intentos"]
            cli.get("/salud")
            ok &= estado["intentos"] == n
            print(f"4. Ya recuperado no vuelve a iniciar: intentos extra={estado['intentos'] - n}")

    print("\nRESULTADO:", "TODO OK" if ok else "FALLO")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
