import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1] / "src"))
from socialvault.utils.validators import safe_filename, normalize_title


def test_safe_filename_preserves_unicode_and_spaces():
    assert safe_filename("Vídeo de prueba — acción") == "Vídeo de prueba — acción"


def test_safe_filename_replaces_invalid_path_characters():
    assert safe_filename('a/b:c*?"<>|\\d') == "a_b_c_________d"


def test_safe_filename_protects_windows_reserved_names():
    assert safe_filename("CON") == "_CON"
    assert safe_filename("NUL.mp4") == "_NUL.mp4"


def test_safe_filename_respects_utf8_byte_limit_without_broken_characters():
    result = safe_filename("😀" * 100, max_length=40)
    assert len(result.encode("utf-8")) <= 40
    assert result == "😀" * 10


def test_normalize_title_decodes_entities_without_corrupting_letters():
    assert normalize_title("Tom &amp; Jerry") == "Tom & Jerry"
    assert normalize_title("xylophone") == "xylophone"
