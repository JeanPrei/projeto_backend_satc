from pydantic import BaseModel

from app.schemas.rota import RotaRead


class ClimaDestinoRead(BaseModel):
    disponivel: bool
    local: str | None = None
    temperatura_c: float | None = None
    precipitacao_mm: float | None = None
    codigo_clima: int | None = None
    aviso: str | None = None


class RotaClimaRead(BaseModel):
    rota: RotaRead
    clima_destino: ClimaDestinoRead
    fonte: str
