from pathlib import Path
from PIL import Image
from io import BytesIO
import httpx
from ..utils.helpers import sha256_file

class ProfileManager:
    def fetch_image(self, url: str, destination: str | Path) -> tuple[str, str]:
        response = httpx.get(url, timeout=20, follow_redirects=True)
        response.raise_for_status()
        image = Image.open(BytesIO(response.content))
        image.verify()
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(response.content)
        return str(destination), sha256_file(destination)
