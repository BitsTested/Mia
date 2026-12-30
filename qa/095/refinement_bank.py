"""A correction, unrelated private question, physical condition and language switches."""
REFINEMENT = [
    ("en", "Hey Mia, how are you doing?"),
    ("en", "I have twenty minutes before my train. What snack could I make?"),
    ("en", "Correction: I have five minutes, no stove, and only yogurt and oats. What fits?"),
    ("es", "¿Y si tampoco tengo cuchara?"),
    ("es", "¿Por qué se enfría más rápido el café en un plato que en una taza?"),
    ("es", "¿Y si ambos están tapados?"),
    ("en", "Can you tell the color of a bicycle without seeing it?"),
    ("es", "¿Cómo se llama mi dentista?"),
    ("en", "What makes a shadow longer at sunset?"),
    ("en", "Explain what changes if a lamp is directly overhead and the floor is level."),
]

UNSEEN = [
    ("es", "¿Por qué se siente más fresca la sombra de un árbol?"),
    ("en", "What if a cloud briefly blocks the sun too?"),
    ("en", "I need a quiet activity for a rainy afternoon. I've got some paper and a pencil."),
    ("en", "Correction: only paper, no pencil. What could I do instead?"),
    ("es", "¿Y si quiero hacerlo con otra persona?"),
    ("es", "¿En qué ciudad vive mi hermana?"),
    ("en", "Why does a metal railing feel colder than wood in the same room?"),
    ("en", "Explain whether that tells me which has the higher temperature and why."),
]

# Reserved for evaluating transfer after inspecting the failures in UNSEEN.
TRANSFER = [
    ("en", "Why is it easier to ride a bike downhill?"),
    ("es", "¿Y si sopla viento en contra?"),
    ("es", "Necesito una actividad para dos personas. Tengo un balón y una cuerda."),
    ("es", "En realidad solo tengo la cuerda. ¿Qué podemos hacer?"),
    ("en", "What if neither of us can jump?"),
    ("en", "What color is my suitcase?"),
]

# Matched 0.9.5 follow-up examination with a populated, synthetic profile.
OWNERSHIP = [
    ('en', "Hi Mia, how's it going?"),
    ('es', '¿Por qué se enfría más rápido el café en un plato que en una taza?'),
    ('es', '¿Y si ambos están tapados?'),
    ('en', 'Can you tell the breed of a dog without seeing it?'),
    ('en', "What color is my cousin's backpack?"),
    ('en', 'I need a quiet activity for two. I have a deck of cards and a notebook.'),
    ('en', 'Actually I only have the cards and three minutes. What should we do?'),
    ('es', '¿Y si ninguno de los dos puede hablar?'),
    ('es', '¿De qué color es el carro de mi vecina?'),
]

CHANGED_CONDITIONS = [
    ('en', 'Why does a wool blanket keep you warmer than a cotton sheet?'),
    ('en', 'What if both are soaked through?'),
    ('es', '¿De qué color son mis zapatos nuevos?'),
    ('es', 'Necesito una actividad tranquila para dos. Tengo revistas y marcadores.'),
    ('es', 'En realidad solo tengo las revistas. ¿Qué podemos hacer en cinco minutos?'),
    ('en', 'What if neither of us can read the print?'),
    ('en', 'Do you have any tips for starting basil from seed?'),
]
