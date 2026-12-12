import re
import unicodedata


_HORIZONTAL_WHITESPACE = re.compile(r"[^\S\r\n]+")


def normalize_text(text: str) -> str:
    """Fold common encoding tricks so rules match what a reader sees.

    - NFKC turns fullwidth letters, ligatures and non-breaking spaces into plain forms.
    - Invisible format characters (Unicode category Cf), such as zero-width
      spaces and bidi overrides, are removed.
    - Runs of spaces and tabs become one space. Line breaks are kept so
      line-anchored regex rules still work.
    """
    text = unicodedata.normalize("NFKC", text)
    text = "".join(char for char in text if unicodedata.category(char) != "Cf")
    return _HORIZONTAL_WHITESPACE.sub(" ", text)
