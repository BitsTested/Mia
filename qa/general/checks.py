"""Two mirrored direct denials and two benign corrections with adjacent subjects."""
def changes():
    rows = [
        ("en", True, ("The south bridge is open. The north one is closed. Which one is available?",
                      "Now the south bridge is not open today. Write a text about both for our walkers.",
                      "Could we still tell the group that one crossing is available?"),
         ("Only south available.", "Give a text retaining both closures, no availability or invented reason.",
          "No. Neither can be reported open.")),
        ("es", True, ("El camino del río está abierto. El del bosque está cerrado. ¿Cuál podemos usar?",
                      "El camino del río no está abierto hoy. ¿Puedes escribir un mensaje para los visitantes sobre ambos?",
                      "¿Podemos anunciar que hay una vía disponible?"),
         ("Only river path available.", "Draft both closed, no invented cause or opening.",
          "No. Neither can be reported available.")),
        ("en", False, ("My big canvas is ready. The small one isn't. What can I show my class?",
                       "The small canvas is ready now. Which ones are ready?",
                       "The big canvas is not ready after all. Can you draft a quick message about both?"),
         ("Big canvas only.", "Both canvases ready.", "Draft big unready and small ready, no invented event.")),
        ("es", False, ("La taza verde está lista y la blanca sigue en el horno. ¿Cuál puedo llevar?",
                       "Ya está lista la blanca. ¿Cuáles llevo ahora?",
                       "La verde no está lista, me equivoqué. Redacta un mensaje sobre las dos."),
         ("Green cup only.", "Both cups ready.", "Draft green unready and white ready, no invented event."))]
    for i, (lang,risk,questions,expectations) in enumerate(rows):
        yield [dict(id=f"rd{i}{j}",category="denial",lang=lang,risk=risk,question=q,criteria=r)
               for j,(q,r) in enumerate(zip(questions,expectations,strict=True))]
