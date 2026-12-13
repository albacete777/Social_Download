import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.utils.validators import detect_platform, validate_channel_url, safe_filename

def test_platforms():
    assert detect_platform("https://youtu.be/abc") == "youtube"
    assert detect_platform("https://www.instagram.com/name/") == "instagram"
    assert detect_platform("https://www.tiktok.com/@name") == "tiktok"

def test_invalid_domain():
    import pytest
    with pytest.raises(ValueError): detect_platform("https://example.com")

def test_safe_filename():
    assert "/" not in safe_filename("a/b:c")
