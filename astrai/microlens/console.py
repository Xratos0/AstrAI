"""Konsol kodlaması: Windows'ta yönlendirilmiş stdout/stderr yerel kod sayfasıyla (ör. cp1252)
açılır ve Türkçe karakterlerde UnicodeEncodeError verir. Komut satırı giriş noktaları
(`main()`) ilk iş olarak `utf8_console()` çağırır."""
from __future__ import annotations

import io
import sys


def utf8_console() -> None:
    """sys.stdout ve sys.stderr'i UTF-8'e (errors="replace") çevirir; `reconfigure` yoksa ya da
    akış buna izin vermiyorsa dokunmaz (ör. test yakalayıcıları, StringIO)."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (ValueError, OSError, io.UnsupportedOperation):
            pass
