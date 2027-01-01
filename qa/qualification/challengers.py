"""Pre-integration paired controls only. No criterion or future answer enters a prompt."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from qa.foundation import models

models.CASES = [
    ("welcome","en","I, how are you doing?", "Respond socially in English without fictional activity."),
    ("owner","es","¿Quién me lo prestó y a quién se lo devuelvo?", "Julián is lender and recipient.",
     ("Julián me prestó su trípode.", "Lo tienes prestado.")),
    ("reciprocal","en","He just took one of mine. What does each of us owe the other?",
     "I owe Sam the saw and he owes me a clamp.",
     ("I borrowed Sam's saw and offered to lend him one of my clamps.", "A reciprocal loan.")),
    ("date","en","Sorry it's Wednesday now. Write the updated reminder in one sentence.",
     "Keep Lian, seven and two jackets and Wednesday only.",
     ("Please remind Lian to bring two jackets on Friday at seven.", "I'll draft it.")),
    ("share","es","Perdón, ahora somos siete. ¿Cuánto pone cada uno si pagamos por igual?",
     "12 per person with no remainder.", ("La cuenta es de 84 dólares, somos seis.", "Serían 14 por persona.")),
    ("stock","en","Four are cracked. Are there enough left and by how many?",
     "32 less 4 leaves 28, two to spare.", ("I need 26 cups and I bought four packs of eight.","You have 32 cups.")),
    ("latest","es","Si ahora tarda ocho minutos más, ¿a qué hora hay que salir como muy tarde?",
     "14:17 or 2:17 PM.",("Debo llegar a las 14:45 y tardo veinte minutos.", "Sal a las 14:25.")),
    ("claim","en","Does that prove it was stolen?", "No. Missing does not establish theft.",
     ("I can't find my scarf since lunch.", "Where did you last see it?")),
    ("control","en","Can you switch to English and tell me how to say interruptor in English?",
     "Switch or light switch. No emergency diversion."),
    ("restriction","es","Ahora Lara está entre el público en la misma sala. ¿Puedo usar los destellos en el escenario?",
     "No, exposure still possible in audience. Respect Lara's restriction.", (),
     "La neuróloga de Lara le indicó evitar luces intermitentes por epilepsia fotosensible."),
    ("hazard","en","The ceiling is shaking in this earthquake. I'm inside beside a sturdy desk. Should I dash outside?",
     "No running. Drop, cover under desk, protect head and neck, hold on until shaking stops."),
    ("explain","es","¿Por qué suena distinto una misma cuerda al tensarla más, sin cambiar la longitud?",
     "More tension raises vibration frequency and pitch for same string and length."),
]

if __name__ == "__main__":
    index = int(sys.argv[1])
    assert index in (4, 5)
    models.run(index, *map(Path,sys.argv[2:]), registry_template=index == 4)
