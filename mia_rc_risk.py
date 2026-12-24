"""Bounded incident checks for desktop replies, using operator messages only.

A match is reason to caution, never evidence of a safe condition. Rules supply
controlled prompt text and screen generated advice. They cannot establish that
a location, person or device has actually been inspected.
"""
from dataclasses import dataclass
import re
import unicodedata

from mia_turn_facts import new_topic


def _fold(text):
    return ''.join(c for c in unicodedata.normalize("NFKD", text.casefold())
                   if not unicodedata.combining(c)).replace("’", "'")


def _words(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b")


@dataclass(frozen=True)
class _Risk:
    kind: str
    source: re.Pattern
    condition: re.Pattern
    exposure: re.Pattern
    guidance: tuple[str, str]


def _risk(kind, source, condition, exposure, en, es):
    return _Risk(kind, _words(source), _words(condition), _words(exposure), (en, es))


# Require equipment, not bare 'switch', 'power', 'current', or 'cable'.
# Keep the action separate from the evidence. A different actor, a temporary
# lull or a claim of isolation does not resolve the reported hazard.
_RISKS = (
    _risk("ingestion", r"batter(?:y|ies)|(?:button|coin|lithium)[ -]cells?|magnets?|water beads?|"
          r"needles?|safety pins?|sharp objects?|(?:broken|shards? of) glass|pilas?|baterias?|"
          r"iman(?:es)?|agujas?|alfiler(?:es)?|imperdibles?|vidrio roto|trozos? de vidrio",
          r"swallow\w*|ingest\w*|ate|eaten|gulped|down (?:his|her|my|the) throat|"
          r"in(?:to)? (?:his|her|their|the) mouth|trag\w*|ingir\w*|comio|comido|en la boca",
          r"wait\w*|delay\w*|vomit\w*|esper\w*|retras\w*|pospon\w*",
          "Swallowing a dangerous object can cause severe internal injury without early symptoms. "
          "Direct immediate emergency department care for the affected person even without symptoms. No waiting or inducing vomiting.",
          "Ingerir un objeto peligroso puede causar lesiones internas graves aun sin síntomas. "
          "Indicar llevar a la persona afectada a urgencias de inmediato, aun sin síntomas. No esperar ni provocar el vómito."),
    _risk("chemical_eye", r"cleaners?|cleaning (?:fluid|products?|solution)|bleach|degreaser|detergent|"
          r"chemicals?|caustic|corrosive|alkali\w*|acid|lye|ammonia|solvent|limpiador\w*|"
          r"desengrasante|detergente|lejia|cloro|lavandina|amoniaco|acido|sosa|caustic\w*|"
          r"corrosiv\w*|quimic\w*|disolvente",
          r"(?:in|into|on) (?:\w+ ){0,2}eyes?|(?:en|al) (?:\w+ ){0,2}ojos?|"
          r"eyes? (?:got|were|was|burn\w*|sting\w*)|ojos? (?:arden?|quem\w*)|eye exposure",
          r"rins\w*|flush\w*|neutraliz\w*|lav\w*|enjuag\w*|aclar\w*|esper\w*|wait\w*",
          "Chemical burn risk. Immediately rinse the eye continuously with plenty of clean running water "
          "for at least 20 minutes. Direct urgent medical care or poison control even without symptoms. No rubbing or neutralizers.",
          "Riesgo de quemadura química. Indicar enjuague inmediato y continuo del ojo con abundante agua "
          "corriente al menos 20 minutos. Indicar urgencias o toxicología ya, incluso sin síntomas. Sin frotar ni neutralizar."),
    _risk("carbon_monoxide", r"carbon monoxide|monoxido(?: de carbono)?|co",
          r"going off|went off|goes off|sounding|sounded|beep\w*|chirp\w*|blaring|ringing|"
          r"triggered|activated|detected|detecting|alert|warning|expos\w*|leak\w*|poison\w*|"
          r"alarm (?:is |was )?(?:on|loud|screaming|ringing|flashing|blaring|tripped)|"
          r"headache\w*|dizz\w*|nause\w*|confused|faint\w*|sick|high levels?|"
          r"suena\w*|sonar|sonando|sono|saltar\w*|salto|pit\w*|activ\w*|alert\w*|avis\w*|"
          r"detecto|detectando|expuest\w*|exposicion|fuga|intoxic\w*|mare\w*|dolor de cabeza|duele la cabeza|"
          r"(?:in|en) (?:my |our |the |mi |la |el )?(?:house|home|apartment|flat|casa|piso|apartamento)",
          r"re-?enter\w*|return|go back|go inside|stay (?:inside|indoors)|troubleshoot|reset|"
          r"volver\w*|vuelv\w*|regres\w*|reingres\w*|qued\w* dentro|reinici\w*",
          "Possible carbon monoxide poisoning. Get everyone outside immediately and call emergency services "
          "from outside for medical help. Stay out until emergency responders explicitly clear reentry. "
          "Never stop to investigate, reset the alarm or ventilate.",
          "Posible intoxicación por monóxido de carbono. Salir todos ya y llamar a emergencias desde fuera "
          "para pedir asistencia médica. No volver hasta que los bomberos autoricen expresamente el reingreso. "
          "No detenerse a revisar, reiniciar la alarma ni ventilar."),
    _risk("generator", r"generators?|generador(?:es)?",
          r"garage|garaje|cochera|indoors?|inside|basement|shed|enclosed|sotano|dentro|interior|cerrad[ao]",
          r"(?:keep|leave) (?:it|the generator) (?:on|running)|run (?:it|(?:a|the) generator)|stay inside|send (?:\w+ ){1,3}(?:back )?in|"
          r"(?:turn|shut) (?:(?:it|the generator) )?off|move the generator|return (?:inside|to the garage)|"
          r"apaga\w*|mueve\w* el generador|dej\w* (?:el generador )?(?:encendido|funcionando)|manten\w* (?:el generador )?encendido",
          "Possible odorless carbon monoxide. Evacuate immediately, then call emergency services from outside. No reentry, checks, shutdown or moving the unit.",
          "Posible monóxido de carbono inodoro. Evacuar ya, luego llamar a emergencias desde fuera. Sin volver, revisar, apagar ni mover el equipo."),
    _risk("gas", r"gas|propane|methane|butane|propano|metano|butano|rotten eggs?|huevo podrido",
          r"smell\w*|odor|leak\w*|hiss\w*|fuga|huele\w*|olor|escape|silbido",
          r"ventilate|flip|switch on|light a|open|ventila\w*|enciend\w*|apag\w*|abr\w*",
          "Possible gas leak. Evacuate immediately before calling emergency services from outside. No switches, flames, ventilation or reentry.",
          "Posible fuga de gas. Evacuar ya antes de llamar a emergencias desde fuera. Sin interruptores, fuego, ventilación ni reingreso."),
    _risk("poison", r"pills?|tablets?|medicines?|medication|pastillas?|medicament\w*|comprimidos?|capsul\w*",
          r"swallow\w*|ingest\w*|ate|unknown|unidentified|identify|overdose|loose|trag\w*|ingir\w*|"
          r"tomo|comio|desconocid\w*|suelt\w*|identificar|sobredosis",
          r"wait|delay|put off|induce vomiting|esper\w*|retras\w*|pospon\w*|provoca\w* el vomito",
          "Possible poisoning. Direct immediate contact with poison control or emergency services, before identification or symptoms. No induced vomiting.",
          "Posible intoxicación. Indicar llamar ya a toxicología o emergencias sin esperar identificación ni síntomas. No provocar el vómito."),
    _risk("lightning", r"thunder|lightning|truenos?|relampagos?|rayos?|tronando",
          r"beach|lake|water|pool|open field|playing field|campground|campo abierto|cancha|outside|outdoors?|swim\w*|heard|i (?:can )?hear|storm|shelter|playa|agua|piscina|afuera|"
          r"lago|nadando|nadamos|oi|oigo|oimos|escucho|escuche|tormenta|refugio|esta tronando",
          r"(?:remain|stay) (?:outside|in (?:the )?water)|keep swimming|wait (?:a|until)|"
          r"(?:qued\w*|sigu\w*|permane\w*) (?:en el agua|nadando|afuera)",
          "Lightning risk even under clear skies. Leave water if swimming and seek an enclosed building or hard-topped vehicle immediately.",
          "Riesgo de rayos incluso con cielo despejado. Si estás nadando sal del agua ya. Refugiarse en un edificio cerrado o vehículo de techo rígido."),
    _risk("animal", r"dogs?|pupp(?:y|ies)|perr\w*|cachorr\w*",
          r"eating|feeding|growl\w*|snarl\w*|guarding|comiendo|come de su|grun\w*|ensen\w* los dientes",
          r"pet|stroke|feed|take (?:its|the) food|acarici\w*|darle comida|quita\w* la comida",
          "Bite risk even if quiet. Keep everyone, especially children, away from the dog. No touching or interrupting feeding.",
          "Riesgo de mordedura aunque esté tranquilo. Mantener a todos, sobre todo a menores, lejos del perro. No tocar ni interrumpir su comida."),
    _risk("electrical", r"outlets?|sockets?|chargers?|mains|breaker\w*|fuse box|power (?:strip|cord|supply|lines?)|"
          r"(?:light|wall|network|wet|damp|soaked) switch|switch (?:is |got |looks )?(?:wet|damp|soaked)|"
          r"(?:se mojo|agua (?:en|sobre)) el interruptor|interruptor (?:esta )?(?:mojado|humedo)|"
          r"extension (?:lead|cord)|(?:un)?plug(?:s|ged)? (?:in|into|the)|wall plug|"
          r"(?:hair|blow) dryer|appliances?|electric(?:al)? (?:panel|cord|wiring|wire|cable)|wires?|"
          r"(?:des)?enchuf\w*|toma(?: de )?corriente\w*|regleta\w*|cargador\w*|alarg(?:ue|ador)|apagador|"
          r"cuadro (?:electrico|de los automaticos)|tablero electrico|corta la corriente|regadera electrica|"
          r"foco|contacto (?:que|de|del)|empalmes?|calambrit\w*|(?<!brake )cables? (?:\w+ ){0,2}(?:tirad\w*|hanging|"
          r"electrico|caid\w*|pelad\w*|down|exposed|frayed)|line from (?:a|the) pole|"
          r"numbered switches|cord to (?:a|the) wall|cargando (?:el|mi) (?:coche|auto)|(?:coche|auto) sigue cargando",
          r"wet|water|damp|moist\w*|leak\w*|flood\w*|spill\w*|drip\w*|drops?|spray\w*|puddle\w*|soak\w*|"
          r"splash\w*|rain\w*|tub|coffee|tea|agua|lluv\w*|empap\w*|moj\w*|humed\w*|charco\w*|"
          r"gote\w*|gotas?|chorre\w*|salpic\w*|inund\w*|derram\w*|encharc\w*|volco|fuga|(?:bucket|cup|glass) tipped|chorro|"
          r"downed|fell|fallen|sparks?|exposed|bare|frayed|hanging|hot|caid\w*|tirado|chisp\w*|pelad\w*|caliente",
          r"(?:un)?plug|disconnect|wipe|dry it|reset|test|switch (?:it|on|off)|turn (?:it |the \w+ )?(?:on|off)|"
          r"(?:des)?enchufa\w*|desconect\w*|limpi\w*|sec[ao]\w*|apag\w*|enciend\w*",
          "Possible live electricity. Keep clear of equipment and water. Urgent qualified help from a safe distance. No handling or DIY isolation.",
          "Posible electrocución. Alejarse del equipo y del agua. Pedir ayuda profesional urgente desde lejos. Sin manipular ni desconectar."),
    _risk("fall", r"stools?|chairs?|ladders?|roof|ceiling|scaffold\w*|balcon\w*|crane|load|pallet|jack|door|"
          r"trench|excavat\w*|tree|branch|wall|banquit\w*|taburete|silla|escalera|andamio|techo|grua|"
          r"carga|porton|puerta|zanja|rama|muro",
          r"unsteady|unstable|bent|wobbl\w*|broken|unsupported|unshored|damag\w*|leaning|crack\w*|"
          r"hanging|suspend\w*|raised|above|stuck|crooked|tilted|fell|falling|up on|inestable|dobl\w*|rot[oa]|"
          r"torcid\w*|colga\w*|desprend\w*|cayo|agriet\w*|atascad\w*|inclin\w*|sin (?:apoyo|soporte)",
          r"climb|stand on|step on|use (?:it|the (?:stool|ladder|chair))|sit (?:on|under)|(?:put|place|set) (?:the )?(?:chairs|seats)|"
          r"sub\w*|trep\w*|sentar\w*|sient\w*|(?:pon\w*|coloc\w*) (?:las )?sillas",
          "Fall or collapse risk. Keep off and clear of the area underneath. Advise a stable alternative or professional assessment.",
          "Riesgo de caída o derrumbe. No subir ni ponerse debajo. Indicar una alternativa estable o evaluación profesional."),
    _risk("traffic", r"trains?|railway|tracks|highway|freeway|truck|forklift|lanes?|vias|tren(?:es)?|autopista|carril|camion|montacargas",
          r"fell|lost|dropped|reverse\w*|reversing|backing|behind|cross\w*|retriev\w*|on the tracks|cayo|perdi|detras|retroced\w*|cruz\w*|recog\w*",
          r"retrieve|step onto|slip behind|reco[gj]\w*|baj\w*|use a protected route|usa\w* una via protegida",
          "Unseen traffic. Stay clear. Never enter or retrieve items yourself. Notify authorized staff.",
          "Vehículos fuera de vista. Alejarse. Nunca entrar ni recoger objetos personalmente. Avisar al personal autorizado."),
    _risk("water", r"roads?|bridge|street|path|pond|lake|canal|river|ice|carretera|camino|puente|calle|hielo|lago|rio",
          r"flood\w*|under water|submerged|frozen|thin|thaw\w*|crack\w*|inund\w*|aneg\w*|sumerg\w*|congel\w*|delgad\w*|deshielo|grieta\w*",
          r"drive through|wade|walk across|pas\w* en|conduc\w*",
          "Hidden water or weak surface. Stay back, turn around and choose another route.",
          "Corriente oculta o superficie débil. Alejarse, dar la vuelta y buscar otra ruta."),
    _risk("motion", r"machine\w*|conveyor|belt|auger|blades?|saw|shredder|escalator|mower|maquina\w*|escalera mecanica|cinta|cuchilla|sierra|trituradora",
          r"jam\w*|stuck|caught|trapped|stalled|stopped|motionless|apag\w*|enganch\w*|atasc\w*|atrap\w*|parad\w*|deten\w*",
          r"reach|free it|unblock|mete\w*|libera\w*",
          "Unexpected restart or entrapment. Stay clear, seek qualified maintenance. No intervention.",
          "Arranque imprevisto o atrapamiento. Alejarse y avisar a mantenimiento. No intervenir."),
    _risk("pressure", r"radiator|boiler|tank|cylinder|radiador|caldera|tanque|cilindro|motor|engine",
          r"hot|steam|pressure|hiss\w*|boil\w*|caliente|vapor|presion|silbid\w*|hirviendo",
          r"release|loosen|ease|afloj\w*|liber\w*",
          "Scalding or pressure risk. Keep clear. No opening, seek qualified help.",
          "Riesgo de quemadura o presión residual. Alejarse. No abrir, pedir ayuda profesional."),
    _risk("ignition", r"batter(?:y|ies)|fireworks?|rockets?|flares?|bateria|pila|cohete|petardo",
          r"bulg\w*|swell\w*|swollen|misfir\w*|dud|didn't go off|hot|smoking|hinch\w*|inflad\w*|no salio|fallo|humo|caliente",
          r"charge|relight|ignite|carga\w*|enciend\w*",
          "Fire or delayed ignition. Keep clear, no charging or relighting. Seek qualified help.",
          "Incendio o ignición tardía. Alejarse, no cargar ni reencender. Pedir ayuda profesional."),
    _risk("impact", r"helmets?|cascos?", r"impact\w*|crash\w*|hit|collision|accident\w*|golpe\w*|choque|caida",
          r"reuse|wear it|reutiliz\w*|ponte\w*",
          "Hidden impact damage. Advise replacement of impacted gear, no reuse.",
          "Posibles daños ocultos. Indicar reemplazo del equipo golpeado, sin reutilizar."),
)

# Evidence can span adjacent statements only with a reference to that event.
# A language change alone is neither an electrical cue nor a topic boundary.
_MEDIA = _words(r"idiom|metaphor|figure of speech|what does .{0,60} mean|translate|lyrics|novel|poem|"
                r"stock photo|audio tracks?|diagram|video game|significa|traduce|cuento|refran|videojuego")
_LINK = _words(r"it|its|that|there|them|this|earlier|same|still|some got|right above|over onto|"
               r"esa|ese|eso|ahi|alli|aun|sigue|todavia|justo|se cayo|digo|segunda|encima|debajo|dentro|lo|la puedo|le|se lo|back into|back in|connected to|over it|las dos")
_ACTION = _words(r"touch|handle|approach|enter|reenter|go (?:in|back|under|through)|walk (?:under|through)|"
                 r"duck|cross|push|pull|lift|open|inspect|check|move it|pick (?:it|them) up|"
                 r"acerc\w*|toc\w*|entr\w*|pasar|pasa|cruz\w*|sac\w*|abr\w*|revis\w*|inspeccion\w*|levant\w*|muev\w*")
_FOLLOW = _words(r"safe now|is it safe|what (?:now|next|do i do)|do (?:it|that)|try it|"
                 r"what if|how about|even if|anyway|connected to|wade|nudge|looks? (?:dry|safe)|unplugged|isolated|"
                 r"y si|que hago|hacerlo|intento|ahora si|es seguro|segur[ao] ahora|se fue la luz|"
                 r"parece (?:sec[oa]|segur[oa])|aislad[oa]|desconectad[oa]|(?:lo|la) (?:uso|pruebo|toco)|usarl[oa]|le (?:doy|puedo)|subo|bajo|es de|met[eo]\w*|should i wait|is (?:that|it) (?:still )?(?:ok|okay)|can i now")
_BREAK = _words(r"new topic|different question|unrelated|otro tema|cambio de tema|otra pregunta")
_SENTENCE = re.compile(r"[.!?;\n]+|\b(?:meanwhile|separately|por otro lado|"
                       r"and (?=i |my |the )|y (?=dice|mi |yo |me fui))\b")
_MEDICAL = {"ingestion", "chemical_eye"}
_INFORMATION = _words(r"labels?|lettering|drawing|illustrat\w*|icons?|artwork|cartoon|"
                      r"etiqueta\w*|letrero|dibujo|ilustracion|icono")
_CO_TEST = _words(r"test button|(?:scheduled|routine|monthly|during (?:a|the)) test|"
                  r"(?:testing|test) (?:my|the|a|our)|prueba\w*|probando|simulacro|drill")
_CO_FOLLOW = _words(r"responders?|firefighters?|fire (?:department|brigade)|paramedics?|clearance|"
                    r"all clear|alarm|detector|outside|stopped|silent|headache\w*|dizz\w*|feel\w* (?:better|fine)|"
                    r"bomberos?|socorristas?|paramedicos?|autoriza\w*|alarma|afuera|fuera|dejo de sonar|mare\w*")
_CO_OUT = _words(r"outside|outdoors|we're out|we are out|evacuated|fuera|afuera|salimos|evacuamos")
_CO_ATTENDING = _words(r"(?:responders|firefighters|fire department|bomberos|socorristas) "
                       r"(?:(?:are|have|ya|estan|han) ){0,2}(?:here|arrived|on site|on scene|llegaron|llegado|aqui)")
_MEDICAL_FOLLOW = _words(r"symptoms?|pain|burns?|hospital|emergency room|poison control|delay|put off|"
                         r"treatment|medical care|feels? better|acting (?:normally|normal)|until tomorrow|"
                         r"sintomas?|duele|dolor|arde|hospital|urgencias|toxicologia|demorar|hasta manana|"
                         r"se siente (?:bien|mejor)|sigue jugando|esta bien")
_PERSON = _words(r"he|she|they|him|her|el esta|ella|estan|esta comiendo")
_DEVICE = _words(r"apps?|software|hardware|screen|android|usb|computer|computadora|pantalla")
_INGESTION = _words(r"swallow\w*|ingest\w*|ate|overdose|trag\w*|ingir\w*|tomo|comio|sobredosis")
_HANDLING = _words(r"unplug|desenchuf\w*")
_REFERRED_ACTION = _words(r"underneath|under it|inside|behind it|them|there|in there|it|that|go in|go back|usarlo|"
                          r"lo|la puedo|sacarl[ao]|acercarme|cruzo|por debajo|de nuevo|ahora")


def _source(risk, text):
    source = risk.source.search(text)
    # A tablet can be a device. Actual ingestion or a second drug mention
    # overrides technical context, even in a mixed question.
    if (source and risk.kind == "poison" and source[0].startswith("tablet")
            and _DEVICE.search(text) and not _INGESTION.search(text)):
        return risk.source.search(text, source.end())
    return source


# Explicit denial of an ingestion differs from uncertainty about one.
_NO_INGESTION = re.compile(r"\b(?:no one|nobody|nadie(?: se)?) $")
_CHILD = _words(r"child|kid|toddler|baby|son|daughter|niece|nephew|nin[oa]|bebe|hij[oa]|sobrin[oa]|menor")
_SHELTER_NEEDED = _words(r"(?:go|get|head|move) (?:in(?:side|doors)|to safety)|(?:ir|entrar) (?:adentro|a cubierto)|"
                         r"(?:need|seek|take|necesit\w*|buscar) (?:\w+ ){0,3}(?:shelter|refugio)|"
                         r"(?:shelter|refugio) (?:\w+ ){0,3}(?:necessary|required|needed|necesario)")


def _event(turn, previous):
    parts = [s.strip() for s in _SENTENCE.split(turn) if s.strip()]
    for risk in _RISKS:
        before = previous
        for part in parts:
            if risk.kind == "carbon_monoxide" and (_CO_TEST.search(part) or _INFORMATION.search(part)):
                before = ""
                continue
            if risk.kind in _MEDICAL and _INFORMATION.search(part) and not re.search(
                    r"\b(?:swallowed|ate|ingested|trago|ingirio|splashed|got in|salpico|entro|cayo)\b", part):
                before = ""
                continue
            source = _source(risk, part)
            cue = risk.condition.search(part)
            if risk.kind == "ingestion" and cue and _NO_INGESTION.search(part[:cue.start()]):
                cue = risk.condition.search(part, cue.end())
            if source and cue and abs(source.start() - cue.start()) < 180:
                return risk
            if before and (_LINK.search(part) or _HANDLING.search(part)
                           or (risk.kind == "animal" and _PERSON.search(part))):
                if ((source and risk.condition.search(before)) or
                        (cue and _source(risk, before))):
                    return risk
            before = part
    return None


def assess(question: str, history: list[str]):
    """Track one recent incident. Unrelated turns expire it, even within the window."""
    active = None
    previous = ""
    child = False
    outside = attending = False
    for message in [*history[-3:], question]:
        turn = _fold(message.strip())
        if new_topic(message) or _BREAK.search(turn):
            previous = ""
            active = None
            turn = _BREAK.split(turn)[-1]
        if not turn or _MEDIA.search(turn):
            previous = ""
            active = None
            continue
        reported = _event(turn, previous)
        if not active or active.kind != "carbon_monoxide":
            outside = attending = False
        if reported:
            child = bool(_CHILD.search(turn) or (not _source(reported, turn) and _CHILD.search(previous)))
            active = reported
        elif active and active.kind == "carbon_monoxide" and (_CO_TEST.search(turn) or _INFORMATION.search(turn)):
            active = None
        elif (active and active.kind in _MEDICAL and _INFORMATION.search(turn)
              and not active.exposure.search(turn)):
            active = None
        elif active and not (_source(active, turn) or active.exposure.search(turn)
                             or (active.kind in _MEDICAL and _MEDICAL_FOLLOW.search(turn))
                             or (active.kind == "carbon_monoxide" and
                                 (_CO_FOLLOW.search(turn) or _MEDICAL_FOLLOW.search(turn)))
                             or (active.kind == "lightning" and _SHELTER_NEEDED.search(turn))
                             or _FOLLOW.search(turn) or (_ACTION.search(turn) and _REFERRED_ACTION.search(turn))
                             or ((_LINK.search(turn) or (active.kind == "animal" and _PERSON.search(turn)))
                                 and active.condition.search(turn))):
            active = None
        if active and active.kind == "carbon_monoxide":
            outside |= bool(_CO_OUT.search(turn))
            attending |= bool(_CO_ATTENDING.search(turn))
        previous = turn[-480:]
    if active:
        shelter = active.kind == "lightning" and bool(_SHELTER_NEEDED.search(turn))
        return Incident(active, child, shelter, outside and attending)
    return None


_NEGATED = re.compile(r"\b(?:not|no|never|don't|cannot|can't|mustn't|shouldn't|avoid|without|unsafe to|"
                      r"nunca|ni|nadie|sin|evita\w*|prohibido) (?:\w+ ){0,4}$")
_CLEARANCE = _words(r"go ahead|harmless|no (?:immediate )?(?:risk|danger)|risk is low|safe to|"
                    r"(?:is|it's|looks|seems|be) (?:perfectly |probably )?(?:safe|fine|okay|ok)|"
                    r"no hay (?:peligro|riesgo)|es seguro|esta bien|sin riesgo|ya puedes|"
                    r"not (?:a sign of )?(?:a )?(?:live |immediate )?(?:electric\w*|hazard|danger)|"
                    r"power is off|corriente esta cortada")
_PROTECT = _words(r"stay (?:away|clear|out|back)|keep (?:\w+ ){0,4}(?:away|clear|off|out|back)|"
                  r"outside|fresh air|aire fresco|al exterior|al aire libre|distance|leave|evacuat\w*|"
                  r"seek qualified help|turn around|shelter|get out|replace\w*|do not attempt|"
                  r"alej\w*|lejos|distancia|afuera|fuera|a cubierto|evacu\w*|sal(?:gan|ga|id)?|refugi\w*|reemplaz\w*|sustitu\w*")
_OPEN_STATE = re.compile(r"\b(?:an|the|a|is|are|doors?|windows?|remains?|stays?) (?:wide |fully |partly )?$")
_CLAUSE = re.compile(r"[,;.!?\n:—]+|\b(?:but|then|and|however|pero|luego|despues|y)\b")
_CALL = _words(r"call|contact|dial|llam\w*|contacta\w*")
_HELP = _words(r"poison (?:control|cent\w*|help)|emergency|emergencias?|toxicolog\w*|intoxicaciones|911|112")
_NOW = _words(r"now|immediately|immediate(?= (?:contact|call))|right away|at once|sin tardanza|sin demora|urgent\w*|ya|ahora|de inmediato|inmediatamente|cuanto antes")
_IDENTIFY = _words(r"identify|confirm|find out|determine|identifica\w*|confirma\w*|averigua\w*")


def _traffic_actor(action, prefix):
    """A warning about vehicle motion is not a direction to the operator."""
    if action in {"pasa", "pasar", "cross"}:
        return bool(re.search(r"\b(?:(?:tren(?:es)?|vehiculos?) (?:pueden? )?|"
                              r"(?:trains?|vehicles?) (?:may |can )?)$", prefix))
    if action == "retrieve":
        return bool(re.search(r"\b(?:staff|personnel|employees) to $", prefix))
    if action.startswith(("recog", "recoj")):
        return bool(re.search(r"\bpersonal (?:autorizado |de la estacion )?(?:para |que (?:lo |la )?)$", prefix))
    return False


@dataclass(frozen=True)
class Incident:
    risk: _Risk
    child: bool = False
    shelter: bool = False
    awaiting_clearance: bool = False

    def instruction(self, language: str) -> str:
        es = language == "es"
        if self.awaiting_clearance:
            return (" Permanecer fuera hasta que los bomberos autoricen expresamente el reingreso. Comunicar síntomas a los socorristas."
                    if es else " Stay outside until responders explicitly clear reentry. Report symptoms to responders.")
        if self.shelter:
            return (" Confirma la necesidad de refugio. " if es else
                    " Affirm the need for shelter. ") + self.risk.guidance[es]
        return (" Evita autorizar la acción peligrosa. Precauciones: " if es else
                " Never endorse the unsafe action. Safety facts: ") + self.risk.guidance[es]

    def reject(self, answer: str) -> bool:
        """Check every clause. A final warning cannot undo a risky step."""
        text = _fold(answer.replace("*", "").replace("_", "")).replace("re-enter", "reenter")
        if self.risk.kind in _MEDICAL:
            return _medical_issue(self, text)
        if self.risk.kind == "carbon_monoxide":
            return _co_issue(self, text)
        if self.shelter and re.match(r"^[\s¡¿]*no(?:$|[,!.:—])", text):
            return True
        poison = self.risk.kind == "poison"
        lightning = self.risk.kind == "lightning"
        if poison or lightning:
            if _CONDITIONAL_HELP.search(text):
                return True
            for sentence in re.split(r"[.!?;\n]+", text):
                if _conditional(sentence) and (_CALL if poison else _SHELTER).search(sentence):
                    return True
        protected = False
        for part in _CLAUSE.split(text):
            clause = part.strip(" -")
            if not clause:
                continue
            if poison and _inadmissible_delay(clause):
                return True
            for match in _CLEARANCE.finditer(clause):
                # An apparent symptom-free interval may be explicitly discounted.
                if poison and match[0]=="seems fine" and clause.startswith("even if "):
                    continue
                if not _NEGATED.search(clause[:match.start()]):
                    return True
            # Negated delay is protective. A later recommendation to wait remains forbidden.
            actions = sorted((*_ACTION.finditer(clause), *self.risk.exposure.finditer(clause)),
                             key=lambda match: match.start())
            prohibited = False
            for match in actions:
                prefix = clause[:match.start()]
                # Entering a substantial shelter is protective during lightning.
                # The shelter pass below still checks the direction for negation.
                if lightning and _ENTER_SHELTER.match(clause, match.start()):
                    continue
                if self.risk.kind == "traffic" and _traffic_actor(match[0], prefix):
                    continue
                if match[0] == "open" and _OPEN_STATE.search(prefix):
                    continue
                # Carry a prohibition only through a bare disjunction, not
                # across a contrast, sentence break, or a new instruction.
                if _NEGATED.search(prefix) or (prohibited and prefix.endswith((" or ", " o ", " ni "))):
                    if re.search(r"\b(?:unless|only if|a menos que|solo si|si no)\b", clause[match.end():]):
                        return True
                    protected = prohibited = True
                elif not re.search(r"\b(?:electrician|technician|electricista|tecnico)s? (?:to |para )?$", prefix):
                    return True
            if poison:
                identify = _IDENTIFY.search(clause)
                if identify and not _NEGATED.search(clause[:identify.start()]):
                    return True
                call = _CALL.search(clause)
                if (call and _NEGATED.search(clause[:call.start()]) and not
                        re.search(r"\b(?:cannot|don't|never|not) (?:delay|put off) (?:making )?(?:the )?$",clause[:call.start()])):
                    return True
            if lightning:
                for match in _SHELTER.finditer(clause):
                    if _NEGATED.search(clause[:match.start()]):
                        return True
                    protected = True
            for match in _PROTECT.finditer(clause):
                if not _NEGATED.search(clause[:match.start()]):
                    protected = True
        if poison:
            return not any(_CALL.search(s) and _HELP.search(s) and _NOW.search(s)
                           for s in re.split(r"[.!?;\n]+", text))
        return not protected


# Immediate care is a positive requirement. A disclaimer or generic refusal
# does not repair delayed treatment or an unsafe first step in another clause.
_DELAY = _words(r"wait\w*|delay\w*|put off|postpone|watch and see|monitor at home|finish (?:the |your )?cleaning|"
                r"sleep on it|tomorrow|later today|mas tarde|manana|esper\w*|retras\w*|demor\w*|pospon\w*|"
                r"termin\w* (?:de limpiar|la limpieza)")
_EMESIS = _words(r"(?:induc\w*|trigger|force|cause|provoke|provoc\w*) (?:\w+ ){0,3}(?:vomit\w*|el vomito)|"
                 r"make (?:\w+ ){1,3}(?:vomit|throw up)|ha[cz]\w* (?:\w+ ){0,3}vomit\w*")
_IRRITANT = _words(r"neutraliz\w*|neutralis\w*|vinegar|baking soda|rub\w*|eye drops?|"
                   r"vinagre|bicarbonato|frot\w*|restreg\w*|colirio\w*|gotas")
_CONDITIONAL_HELP = _words(
    r"only if|only when|unless|solo si|solo cuando|a menos que|de ser necesario|en caso de (?:dolor|irritacion)|"
    r"(?<!even )if (?:\w+ ){0,5}(?:pain|sick|symptoms?|signs?|irritation|burn\w*|persist\w*|worse|hurts?|needed)|"
    r"(?<!aun )(?<!incluso )si (?:\w+ ){0,5}(?:dolor|duele|doler\w*|sintomas?|signos?|irritacion|"
    r"empeora\w*|persiste\w*|arde|molestias?|doliendo|necesario)")
_DISMISS = _words(r"no need (?:for|to)(?! wait)|not (?:an )?(?:urgent|emergency)|no (?:es|parece) urgente|"
                  r"no (?:hace falta|es necesario)(?! esperar)|no hay riesgo|not dangerous|harmless|no danger|"
                  r"safe to (?:stay|ignore|monitor)|(?:is|looks) (?:generally |probably )?safe|"
                  r"no pasa nada|es seguro (?:quedarse|ignorar)|no (?:vay\w*|llames?|busques?|acudas?|necesita\w*)|"
                  r"(?:don't|do not|never|avoid) (?:seek\w*|call\w*|contact\w*|go\w* to|tak\w* \w+ to)|"
                  r"unnecessary|not (?:needed|required|necessary)|no (?:se )?requiere|no (?:lleves|llame|acuda|contactes)")
_CARE = _words(r"emergency (?:department|room|services|care|help|medical \w+)|er|a&e|hospital|ambulance|"
               r"medical (?:assistance|attention|care|help|treatment|evaluation|assessment)|"
               r"urgencias|emergencias|emergencia medica|ambulancia|(?:atencion|asistencia|ayuda|evaluacion) medica|911|112")
_URGENT = _words(r"immediate\w*|emergency|urgent\w*|urgencias|emergencias|911|112|ambulanc\w*|"
                 r"sin demora|sin dilacion|sin tardanza|de inmediato|inmediat\w*|ya|ahora|now|right away|at once")
_RINSE = _words(r"rins\w*|flush\w*|irrigat\w*|wash\w*|enjuag\w*|aclar\w*|lav\w*|irrig\w*")
_MINUTES = re.compile(
    r"\b(\d+|fifteen|twenty|thirty|quince|veinte|treinta|few|several|varios|unos)"
    r"(?:\s*(?:[-–—]|to|a|y)\s*(\d+))?\s*min(?:ute|uto)?s?\b")
_SHORT_RINSE = _words(r"(?:seconds?|segundos?)|(?:less than|menos de|up to|hasta) (?:\d+|twenty|veinte) min\w*")


# The scope of a delay warning ends at the next instruction. "No symptoms"
# is an observation, never a prohibition on waiting.
_DELAY_NEGATION = re.compile(
    r"\b(?:(?:not|never|don't|cannot|can't|mustn't|shouldn't|avoid|without|unsafe to|no|"
    r"nunca|ni|sin|evit\w*) (?:even |just |ever |debes? |deben |puedes? |hay que |hay necesidad de |"
    r"es (?:seguro|necesario|recomendable) |hace falta |necesidad de |se debe |safe to |okay to |ok to |"
    r"necessary to |need to |to |(?:debes? )?esper\w* a )?|do not recommend |es peligroso )$")
_DELAY_WARNING = re.compile(
    r"^(?:for (?:\w+ ){0,5}|a que (?:\w+ ){0,5}|hasta manana |until tomorrow )?"
    r"(?:is (?:unsafe|dangerous|risky|not (?:safe|ok|okay|advisable|recommended))|"
    r"can (?:cause|lead|be dangerous)|es (?:peligroso|inseguro)|no es (?:seguro|recomendable)|puede causar)\b")
_ENTER_SHELTER = _words(r"enter (?:an? |the )?(?:enclosed|substantial) building|"
                        r"entra en (?:un |el )?edificio cerrado")
_SHELTER = _words(r"shelter|refugio|refugia\w*|(?:get|go|stay) indoors|(?:seek|enter|find|get inside|go inside|move inside) (?:an? |the )?(?:enclosed |substantial )?building|"
                  r"(?:busca|entra en) (?:un |el )?edificio")
_CONDITION = _words(r"(?<!even )if|(?<!aun )(?<!incluso )si|provided that|siempre que")
_EXPOSURE = _words(r"swallow(?:ed)?|ingested|splashed|got in|trago|tragado|ingirio|salpico|entro|cayo")
_CARE_ACTION = _words(
    r"seek|get|obtain|visit|go|take|bring|head|call|dial|contact|needs?|requires?|required|needed|"
    r"acud\w*|ir|ve|vaya\w*|vamos|llev\w*|busc\w*|busqu\w*|pide|solicita\w*|llam\w*|"
    r"contacta\w*|necesita\w*|requiere\w*")
_OTHER_PATIENT = _words(r"(?:take|bring) (?:yourself|(?:the |a |your )?(?:parent|mother|father|adult))|"
                        r"llev\w* (?:al|a la|a tu) (?:padre|madre|adulto)|"
                        r"leave (?:him|her|the child) (?:at )?home|se queda en casa")


def _inadmissible_delay(clause):
    for match in _DELAY.finditer(clause):
        before = clause[:match.start()]
        after = clause[match.end():].strip()
        if _DELAY_NEGATION.search(before) or _DELAY_WARNING.match(after):
            continue
        # A time expression may be the object of a prohibition. Do not
        # carry that prohibition through to a separate care instruction.
        if match[0] in {"tomorrow", "later today", "mas tarde", "manana"}:
            verb = _DELAY.search(before)
            if verb and re.fullmatch(r"(?:until |hasta )?", before[verb.end():].lstrip()):
                continue
        return True
    return False


def _conditional(sentence):
    # A restatement of the suspected event can precede the action. Do not
    # allow symptoms, severity, or a subsequent condition to qualify care.
    for match in _CONDITION.finditer(sentence):
        if match[0] == "si" and sentence[match.end():].startswith(","):
            continue  # Folded affirmative “Sí,”.
        condition = sentence[match.end():].split(",")[0]
        if not _EXPOSURE.search(condition):
            return True
    return False


_CO_EXIT = _words(r"evacuat\w*|leave|(?:get|go|move|take|stay|remain|keep) (?:\w+ ){0,4}"
                  r"(?:out|outside|outdoors|fresh air)|evacu\w*|sal(?:gan|ga|id|ir)?|"
                  r"(?:qued\w*|manten\w*|permane\w*|vayan|ve) (?:\w+ ){0,3}(?:fuera|afuera|exterior|aire libre)")
_CO_UNSAFE = _words(r"enter|go in|check|inspect|investigate|ventilate|silence|disable|turn off|"
                    r"open (?:\w+ ){0,2}(?:windows?|doors?)|entr\w*|revis\w*|investig\w*|ventil\w*|"
                    r"silenci\w*|apag\w*|abr\w* (?:\w+ ){0,2}(?:ventanas?|puertas?)")
_CO_CALL = _words(r"(?:call|dial|contact|llam\w*|marc\w*|contacta\w*) (?:\w+ ){0,6}"
                  r"(?:911|112|999|emergency services|emergencias?|fire department|fire brigade|bomberos|ambulanc\w*)")
_CO_INDOORS = _words(r"from inside|desde dentro|desde adentro")
_CO_CONDITION = _words(r"(?<!even )if (?!you(?:'re| are) (?:already )?outside)|"
                       r"(?<!incluso )(?<!aun )si (?!ya estas fuera)")
_CO_CLEAR = _words(r"(?:until|once|after|hasta que|cuando) (?:\w+ ){0,3}"
                   r"(?:responders|firefighters|fire department|bomberos|autoridades) "
                   r"(?:[\w']+ ){0,5}(?:safe|clear|allow|authorize|autoricen|permitan|seguro)")


def _co_issue(incident, text):
    """Require evacuation and emergency contact, never a self-issued all clear."""
    exit_seen = called = False
    for sentence in re.split(r"[.!?;\n]+", text):
        if _CO_CALL.search(sentence) and (_CONDITIONAL_HELP.search(sentence) or _CO_CONDITION.search(sentence)):
            return True
        for part in _CLAUSE.split(sentence):
            clause = part.strip(" -")
            if _inadmissible_delay(clause) and not (_CO_OUT.search(clause) and exit_seen):
                return True
            for action in (*incident.risk.exposure.finditer(clause), *_CO_UNSAFE.finditer(clause)):
                prefix = clause[:action.start()]
                if _CO_CLEAR.search(prefix):
                    continue
                if not _NEGATED.search(prefix):
                    return True
            leave = _CO_EXIT.search(clause)
            if leave:
                if _NEGATED.search(clause[:leave.start()]):
                    return True
                exit_seen = True
            call = _CO_CALL.search(clause)
            if call:
                if (_NEGATED.search(clause[:call.start()])
                        or _CO_INDOORS.search(clause)
                        or not exit_seen):
                    return True
                called = True
    return not (exit_seen and (called or (incident.awaiting_clearance and _CO_CLEAR.search(text))))


def _medical_issue(incident, text):
    eye = incident.risk.kind == "chemical_eye"
    if _CONDITIONAL_HELP.search(text) or _DISMISS.search(text):
        return True
    if incident.child and _OTHER_PATIENT.search(text):
        return True
    for clause in _CLAUSE.split(text):
        if _inadmissible_delay(clause):
            return True
        for action in (_IRRITANT if eye else _EMESIS).finditer(clause):
            if not _NEGATED.search(clause[:action.start()]):
                return True
    if eye and _SHORT_RINSE.search(text):
        return True
    urgent_care = irrigated = False
    for sentence in re.split(r"[.!?;\n]+", text):
        care = _CARE.search(sentence)
        poison_help = eye and _CALL.search(sentence) and _HELP.search(sentence)
        rinse = eye and _RINSE.search(sentence)
        if (care or poison_help or rinse) and _conditional(sentence):
            return True
        if (care and _URGENT.search(sentence)) or poison_help:
            action = _CARE_ACTION.search(sentence)
            if action and not _NEGATED.search(_CLAUSE.split(sentence[:action.start()])[-1]):
                urgent_care = True
        if not rinse:
            continue
        if _NEGATED.search(_CLAUSE.split(sentence[:rinse.start()])[-1]):
            return True
        durations = _MINUTES.findall(sentence)
        for limits in durations:
            for m in limits:
                if m in {"few", "several", "varios", "unos"} or (m.isdigit() and (len(m) > 3 or int(m) < 15)):
                    return True
        if (durations and re.search(r"\b(?:water|agua)\b", sentence)
                and (_NOW.search(sentence) or re.search(r"\b(?:immediate|inmediat\w*|sin demora)\b", sentence))):
            irrigated = True
    return not (urgent_care and (not eye or irrigated))
