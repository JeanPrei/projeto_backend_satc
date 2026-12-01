import unittest
from decimal import Decimal
from unittest.mock import Mock, patch

import httpx

from app.models.rota import Rota
from app.service.clima import RotaClimaService


class RespostaExterna:
    def __init__(self, dados):
        self.dados = dados

    def raise_for_status(self):
        return None

    def json(self):
        return self.dados


class RotaClimaServiceTests(unittest.TestCase):
    def setUp(self):
        self.rota = Rota(
            id=3,
            origem="Criciúma",
            destino="Florianópolis",
            distancia_km=Decimal("200.00"),
            tempo_estimado_horas=Decimal("3.00"),
        )
        self.repository_patcher = patch(
            "app.service.clima.RotaRepository"
        )
        self.repository_class = self.repository_patcher.start()
        self.addCleanup(self.repository_patcher.stop)
        self.repository_class.return_value.buscar_por_id.return_value = self.rota
        self.service = RotaClimaService(Mock())

    @patch("app.service.clima.httpx.get")
    def test_combine_rota_com_clima_externo(self, get):
        get.side_effect = [
            RespostaExterna(
                {
                    "results": [
                        {
                            "name": "Florianópolis",
                            "latitude": -27.59,
                            "longitude": -48.55,
                        }
                    ]
                }
            ),
            RespostaExterna(
                {
                    "current": {
                        "temperature_2m": 22.4,
                        "precipitation": 0,
                        "weather_code": 1,
                    }
                }
            ),
        ]

        resultado = self.service.consultar(3)

        self.assertEqual(resultado.rota.id, 3)
        self.assertTrue(resultado.clima_destino.disponivel)
        self.assertEqual(resultado.clima_destino.temperatura_c, 22.4)
        self.assertEqual(get.call_count, 2)
        self.assertEqual(get.call_args.kwargs["timeout"], 5.0)

    @patch(
        "app.service.clima.httpx.get",
        side_effect=httpx.TimeoutException("timeout"),
    )
    def test_falha_externa_preserva_rota_e_indica_fallback(self, get):
        resultado = self.service.consultar(3)

        self.assertEqual(resultado.rota.id, 3)
        self.assertFalse(resultado.clima_destino.disponivel)
        self.assertIsNotNone(resultado.clima_destino.aviso)
        self.assertIsNone(resultado.clima_destino.temperatura_c)
        get.assert_called_once()

    @patch("app.service.clima.httpx.get")
    def test_destino_sem_geocodificacao_retorna_fallback(self, get):
        get.return_value = RespostaExterna({"results": []})

        resultado = self.service.consultar(3)

        self.assertFalse(resultado.clima_destino.disponivel)
        self.assertIn("não foi localizado", resultado.clima_destino.aviso)
        get.assert_called_once()


if __name__ == "__main__":
    unittest.main()
