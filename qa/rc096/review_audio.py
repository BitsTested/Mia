"""Fresh synthetic microphone review cases. Keep rejected, mixed and noisy trials separate."""
from pathlib import Path
import sys

import recognition as test


def samples():
    for locale, kind, text, speed in (
            ("en-us", "greeting", "Hi, how are you doing?", 165),
            ("en-us", "hesitation", "Hey, uh, can you hear me?", 183),
            ("en-us", "negation", "Do not turn off the light.", 162),
            ("en-us", "name", "Is that Daniela's notebook?", 150),
            ("en-us", "quantity", "I have sixteen stamps and sixty cards.", 153),
            ("es-419", "greeting", "Hola, ¿cómo estás hoy?", 165),
            ("es-419", "hesitation", "Este, ¿puedes repetir lo último?", 176),
            ("es-419", "negation", "No lleves esos vasos.", 157),
            ("es-419", "name", "¿Dónde dejó Rafael su chaqueta?", 155),
            ("es-419", "quantity", "Guarda quince bolsas y cincuenta cajas.", 150)):
        yield locale, kind, text, test.synth(text, locale, speed)
    for row in original():
        if row[1] in ("noise", "mixed", "silence", "noise_only"):
            yield row


if __name__ == "__main__":
    original = test.cases
    test.cases = samples
    test.run(Path(sys.argv[1]), Path(sys.argv[2]))
