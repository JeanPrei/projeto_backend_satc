import httpx
from sqlalchemy.orm import Session

from app.repository.rota import RotaRepository
from app.schemas.clima import ClimaDestinoRead, RotaClimaRead


GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
FONTE_CLIMA = "Open-Meteo"
TIMEOUT_SEGUNDOS = 5.0


class ClimaExternoIndisponivel(Exception):
    """Indica que não foi possível obter dados válidos do serviço de clima."""


class RotaClimaService:
    def __init__(self, db: Session):
        self.repository = RotaRepository(db)

    def consultar(self, rota_id: int) -> RotaClimaRead | None:
        rota = self.repository.buscar_por_id(rota_id)
        if rota is None:
            return None

        try:
            clima = self._buscar_clima(rota.destino)
        except ClimaExternoIndisponivel as erro:
            clima = ClimaDestinoRead(
                disponivel=False,
                aviso=str(erro),
            )

        return RotaClimaRead(
            rota=rota,
            clima_destino=clima,
            fonte=FONTE_CLIMA,
        )

    def _buscar_clima(self, destino: str) -> ClimaDestinoRead:
        geocodificacao = self._obter_json(
            GEOCODING_URL,
            {
                "name": destino,
                "count": 1,
                "language": "pt",
                "format": "json",
            },
        )
        resultados = geocodificacao.get("results")
        if not isinstance(resultados, list) or not resultados:
            raise ClimaExternoIndisponivel(
                "O destino não foi localizado pelo serviço de geocodificação."
            )

        try:
            local = resultados[0]
            latitude = float(local["latitude"])
            longitude = float(local["longitude"])
            nome_local = str(local["name"])
        except (KeyError, TypeError, ValueError, OverflowError) as erro:
            raise ClimaExternoIndisponivel(
                "O serviço de geocodificação retornou dados inválidos."
            ) from erro

        previsao = self._obter_json(
            FORECAST_URL,
            {
                "latitude": latitude,
                "longitude": longitude,
                "current": "temperature_2m,precipitation,weather_code",
                "timezone": "auto",
            },
        )

        try:
            atual = previsao["current"]
            return ClimaDestinoRead(
                disponivel=True,
                local=nome_local,
                temperatura_c=float(atual["temperature_2m"]),
                precipitacao_mm=float(atual["precipitation"]),
                codigo_clima=int(atual["weather_code"]),
            )
        except (KeyError, TypeError, ValueError, OverflowError) as erro:
            raise ClimaExternoIndisponivel(
                "O serviço de clima retornou dados inválidos."
            ) from erro

    @staticmethod
    def _obter_json(url: str, parametros: dict) -> dict:
        try:
            resposta = httpx.get(
                url,
                params=parametros,
                timeout=TIMEOUT_SEGUNDOS,
            )
            resposta.raise_for_status()
            dados = resposta.json()
        except httpx.HTTPError as erro:
            raise ClimaExternoIndisponivel(
                "O serviço externo de clima está temporariamente indisponível."
            ) from erro
        except ValueError as erro:
            raise ClimaExternoIndisponivel(
                "O serviço externo de clima retornou uma resposta inválida."
            ) from erro

        if not isinstance(dados, dict):
            raise ClimaExternoIndisponivel(
                "O serviço externo de clima retornou uma resposta inválida."
            )

        return dados
