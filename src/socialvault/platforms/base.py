from abc import ABC, abstractmethod
from typing import Iterable

class PlatformAdapter(ABC):
    platform: str

    @abstractmethod
    def validate_url(self, url: str) -> bool: ...

    @abstractmethod
    def list_posts(self, channel_url: str) -> Iterable[dict]: ...

    def get_profile(self, channel_url: str) -> dict:
        raise NotImplementedError(f"{self.platform}: consulta de perfil no implementada.")

    def limitations(self) -> str:
        return "La disponibilidad depende del extractor, acceso público y cambios de la plataforma."
