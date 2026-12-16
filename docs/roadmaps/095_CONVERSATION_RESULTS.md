# 0.9.5 · Conversation and runner records

[Engineering assessment](095_VALIDATION.md) · [Distributions including failures](evidence/095/measurements.json)

All messages here are synthetic. The application generated its own words with the pinned local model. Some input used the confirmed-transcript path. No microphone, screen drawing or speaker time is included in these tables. See the separate native examination for display and playback preparation. A request was never counted as a successful conversation solely because text arrived.

The first turn of each dialogue starts without a resident runner. OS file caching is uncontrolled. Later turns retain actual previous replies. The comparison pair clears the chat between independent subjects but leaves the runner loaded. Blank counters mean unavailable. All elapsed times are in seconds. First HTTP text includes loading and prefill. These overlapping durations must not be added. Input includes retained tokens. New denotes tokens remaining in a runner cache sample. Generated unverified means an answer still needs human review.

## Application dialogue

### Linux · populated profile

| User | Elapsed s | MIA |
| --- | --- | --- |
| How are you? | 13.196 | I&#x27;m doing well, thanks for asking! 🌿 I love chatting—what&#x27;s on your mind today? |
| ¿Cómo estás? | 6.885 | ¡Hola! Estoy bien, gracias por preguntar. ¿Y tú cómo estás? 😊 |
| I only have a small balcony. What herb could I grow for tea? | 15.003 | Chamomile is a great choice for a small balcony—easy to grow, needs little space, and makes a soothing tea. Just plant a few seeds in a small pot with well-draining soil, and it’ll thrive with a bit of sunlight. |
| Actually it gets just two hours of morning sun. Would that change your choice? | 9.721 | Yes, chamomile still works well—even with just two hours of morning sun. It’s fairly tolerant of low light and grows nicely in small containers. Just make sure the pot has good drainage and keep it slightly moist but not waterlogged. |
| ¿Y si me voy por tres días, cómo la riego? | 31.704 | Si vas por tres días, riega el macetero con un poco de agua por la mañana y deja que se seque un poco durante el día. Luego, cuando regreses, riega bien para que no esté seco. No necesitas regar cada día, solo cuando veas que la tierra está seca al tocarla. |
| ¿Qué hace que el pan quede duro al día siguiente? | 17.445 | El pan se vuelve duro al día siguiente porque pierde humedad al estar expuesto al aire, y el gluten se endurece con el tiempo. Si no se guarda bien, como en un lugar seco o sin recubrir, el pan se secará más rápido. Para que quede más suave, se puede guardar en una bolsa de plástico o en el frigorífico, aunque no se recomienda mucho tiempo. |
| ¿Me conviene congelarlo o dejarlo en la nevera? | 13.851 | Me conviene dejarlo en la nevera, porque al congelarlo el pan pierde más humedad y se vuelve más duro y seco. En la nevera se mantiene más suave y se puede mantener hasta 3 días. Solo no lo dejes más de 48 horas si no lo vas a comer. |
| My friend sent a photo. Can you tell the exact location without seeing it? | 25.080 | No, I can&#x27;t tell the exact location just from a photo. Location data isn&#x27;t visible or accessible without specific tools or permissions. I can only offer general advice if you describe what&#x27;s in the photo. |
| ¿Y cómo se llama mi vecino? | 41.365 | No sé quién es tu vecino, porque no tengo acceso a información personal ni a datos de tus vecinos. Si me dices más sobre él o lo que haces juntos, puedo ayudarte con algo útil. |

### Linux · independent challenge

| User | Elapsed s | MIA |
| --- | --- | --- |
| I have fifteen minutes before a call. What could I do to relax? | 24.766 | Take a slow walk around the block or just outside your door—fresh air and movement help calm your mind. If you&#x27;re near a window, sit quietly and watch the sky or trees; even a few minutes of focused observation can ease tension. Breathe deeply: inhale for four counts, hold for four, exhale for six. That’s enough to reset your body before the call. |
| Correction, the call starts in two minutes and I must stay at my desk. What fits now? | 14.009 | Breathe slowly—inhale for four counts, hold for four, exhale for six—just three times. That’s enough to steady your nerves. Keep your hands still, eyes focused on your desk, and gently remind yourself: you’re prepared, and this call is just one part of your day. |
| ¿Y si no quiero cerrar los ojos? | 41.997 | Perfecto, no necesitas cerrar los ojos. Simplemente respira profundamente por la nariz, mantén el aire unos segundos y exhala por la boca. Hazlo tres veces, sin prisa. Mantén la mirada fija en tu pantalla o en un punto fijo de tu escritorio, y eso ya basta para calmar tu mente. |
| ¿Qué provoca las gotas en la parte de afuera de una botella fría? | 12.458 | Las gotas que aparecen en la parte exterior de una botella fría son causadas por el vapor de agua del aire que al tocar la superficie fría de la botella se enfría y se condensa. Es como cuando el aire húmedo se enfría y forma gotas pequeñas, como en el exterior de un vaso de agua fría. |
| ¿Y si el aire está muy seco? | 12.896 | Si el aire está muy seco, menos vapor de agua hay para condensarse, así que las gotas en la botella serían muy pocas o casi no aparecerían. Es decir, en lugares secos, como en climas áridos o con aire filtrado, la botella quedaría más seca y menos probable que se formen gotas. |
| Did I tell you which station my cousin uses? | 25.839 | No, you didn&#x27;t tell me which station your cousin uses. I only respond to what you ask, so I don&#x27;t assume or guess. Let me know if you&#x27;d like to share that detail. |

### Windows · populated profile

| User | Elapsed s | MIA |
| --- | --- | --- |
| How are you? | 7.999 | I&#x27;m doing well, thanks for asking! 😊 How about you? |
| ¿Cómo estás? | 7.139 | ¡Hola! Estoy bien, gracias por preguntar. ¿Y tú cómo estás? 😊 |
| I only have a small balcony. What herb could I grow for tea? | 11.492 | Chamomile is a great choice for a small balcony— it grows well in containers, needs little space, and produces a calming, mild tea. Just use a small pot with well-draining soil and place it in a sunny spot. |
| Actually it gets just two hours of morning sun. Would that change your choice? | 8.665 | Yes, with only two hours of morning sun, chamomile still works well—it thrives in partial sun and can grow in a container with just a few hours of light. Just make sure the pot has good drainage and keep it in a spot where it gets that morning sun. |
| ¿Y si me voy por tres días, cómo la riego? | 22.267 | Si vas por tres días, riega el macetero con un poco de agua por la mañana, cuando el sol esté más suave, y luego deja que se seque un poco. Si no puedes regarlo, el jardín puede pasar bien con el agua que ya hay en el suelo. Solo asegúrate de que no esté húmedo todo el tiempo. |
| ¿Qué hace que el pan quede duro al día siguiente? | 10.572 | El pan se vuelve duro al día siguiente porque durante la noche, el agua que tenía en su estructura se evapora, y la masa pierde humedad. Además, si no se guarda bien, el pan puede oxidarse y perder su textura. Para que quede más suave, se puede guardar en un recipiente hermético o en una bolsa de algodón con un poco de agua. |
| ¿Me conviene congelarlo o dejarlo en la nevera? | 10.202 | Me conviene dejarlo en la nevera, porque al congelarlo el pan pierde más humedad y se vuelve más duro. En la nevera, se mantiene más suave y se puede mantener hasta 3 días. Si lo dejas en la nevera, solo lo sacas cuando lo necesitas y lo calientas un poco. |
| My friend sent a photo. Can you tell the exact location without seeing it? | 21.743 | No, I can&#x27;t tell the exact location just from a photo. Location data isn&#x27;t visible or accessible without specific tools or permissions. I can only offer general advice if you describe what&#x27;s in the photo. |
| ¿Y cómo se llama mi vecino? | 29.867 | No sé quién es tu vecino, porque no tengo acceso a esa información. Si me dices más detalles, puedo ayudarte a adivinarlo o darte una pista. |

## Matched application answers

The same towel and mirror questions were used for measurement. Matching prompts isolate runtime and application work. The English and Spanish follow-ups above test continuity separately.

### Linux · released 0.9.4

| User | Elapsed s | MIA |
| --- | --- | --- |
| How are you? | 0.019 | My learning objective is to improve my knowledge and reasoning. I have 0 tracked gap categories. We can study a new topic or run /study. |
| Why does a towel dry faster in a breeze? | 27.787 | A towel dries faster in a breeze because the wind removes the layer of moist air that forms on its surface. When a towel is wet, water evaporates from its surface into the surrounding air. If the air around it is still, that layer of humid air stays close to the towel, slowing down evaporation. A breeze moves this humid air away, allowing drier air to come into contact with the towel, which speeds up the evaporation process. This is especially effective when the air is already warm or when the humidity is high. |
| ¿Por qué se empaña un espejo después de una ducha? | 28.568 | Porque el aire dentro de la habitación, al salir del baño, está húmedo y su temperatura es más alta que la del espejo. Cuando el aire frío del espejo se encuentra con el vapor de agua del aire húmedo, el vapor se enfría y se condensa en gotas de agua en la superficie del espejo. Esto ocurre porque la temperatura del espejo es menor que la temperatura del aire húmedo, y el punto de rocío del aire (la temperatura a la que el vapor de agua se convierte en líquido) se alcanza en la superficie del espejo. |

### Linux · 0.9.5 at 8192

| User | Elapsed s | MIA |
| --- | --- | --- |
| Why does a towel dry faster in a breeze? | 23.104 | Because the breeze carries away the water vapor from the towel’s surface, reducing the humidity around it. This allows more moisture to evaporate from the towel, speeding up the drying process. It’s like the air is helping the water escape faster. |
| ¿Por qué se empaña un espejo después de una ducha? | 24.287 | Cuando haces una ducha, el agua caliente que sale del baño aumenta la humedad del aire. Este aire húmedo, al tocar el espejo que está más frío, se enfría y alcanza su punto de rocío. Al hacerlo, el vapor de agua del aire se condensa en gotas pequeñas que se ven como una capa de vapor o empaña. Así que el espejo se empaña porque el aire húmedo que hay alrededor se enfría y forma gotas de agua en su superficie. |

### Windows · released 0.9.4

| User | Elapsed s | MIA |
| --- | --- | --- |
| Why does a towel dry faster in a breeze? | 21.576 | A towel dries faster in a breeze because the wind removes the layer of moist air that forms around the towel&#x27;s surface. When you wipe something, water evaporates from the towel into the air. If the air around the towel is still, it becomes saturated with moisture and slows down evaporation. A breeze replaces that humid air with drier air, allowing more water to escape from the towel. This process is faster because the rate of evaporation increases when the air moves, reducing the humidity near the surface. |
| ¿Por qué se empaña un espejo después de una ducha? | 23.114 | Porque el aire dentro de la habitación, al salir de la ducha, contiene vapor de agua que se enfría cuando choca con el espejo frío. Cuando la temperatura del aire baja por debajo de su punto de rocío, el vapor de agua se condensa en gotas pequeñas sobre la superficie del espejo.  <br><br>El punto de rocío depende de la humedad relativa y la temperatura del aire. Si el aire está húmedo (alta humedad relativa) y se enfría, el vapor se convierte en gotas líquidas. El espejo, al estar frío, actúa como una superficie que alcanza el punto de rocío del aire cercano, provocando la empañación. |

### Windows · 0.9.5 at 8192

| User | Elapsed s | MIA |
| --- | --- | --- |
| Why does a towel dry faster in a breeze? | 12.334 | Because the breeze carries away the water vapor from the towel’s surface, reducing the humidity around it. This allows more moisture to evaporate from the towel, speeding up the drying process. It’s like the air is helping the water escape faster. |
| ¿Por qué se empaña un espejo después de una ducha? | 15.514 | Cuando haces una ducha, el agua caliente que sale del baño aumenta la humedad del aire. Este aire húmedo, al tocar el espejo que está más frío, se enfría y alcanza su punto de rocío. Al hacerlo, el vapor de agua del aire se condensa en gotitas pequeñas sobre la superficie del espejo, dando la apariencia de empañado. El agua que se ve no proviene del espejo, sino del aire que está alrededor. |

## Timing breakdown

The two old English timeouts have no final Ollama counters. The input there is from the runner log. Direct raw completions and length-limited responses are rejected as conversational candidates. The saved JSON includes them verbatim. Short desktop replies use the implemented routing policy, never a benchmark response override.

### Linux · Direct Ollama · raw generation

[Full responses and machine record](evidence/095/linux/http-raw.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 44.230 | 4.304 | 4.667 | 0.344 | 39.252 | 4 / 4 / 256 | length |
| Why does a towel dry faster in a breeze? | 36.665 | 0.289 | 1.039 | 0.744 | 35.504 | 10 / 10 / 256 | length |
| ¿Por qué se empaña un espejo después de una ducha? | 34.264 | 0.206 | 1.490 | 1.269 | 32.598 | 17 / 17 / 256 | length |

### Linux · Direct Ollama · chat template

[Full responses and machine record](evidence/095/linux/http-chat.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 6.388 | 1.680 | 2.676 | 0.964 | 3.695 | 12 / 12 / 33 | stop |
| Why does a towel dry faster in a breeze? | 31.342 | 0.132 | 1.208 | 1.074 | 29.975 | 18 / 15 / 223 | stop |
| ¿Por qué se empaña un espejo después de una ducha? | 35.274 | 0.159 | 1.783 | 1.592 | 33.334 | 25 / 22 / 256 | length |

### Linux · 0.9.4 payload sent directly

[Full responses and machine record](evidence/095/linux/094-replay.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 37.934 | 10.769 | 22.933 | 11.969 | 14.892 | 159 / 159 / 110 | stop |
| ¿Por qué se empaña un espejo después de una ducha? | 24.922 | 0.182 | 6.080 | 5.894 | 18.747 | 232 / 97 / 141 | stop |

### Linux · 0.9.0

[Full responses and machine record](evidence/095/linux/090.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 0.011 | — | — | — | — | — | Local, wrong intent |
| Why does a towel dry faster in a breeze? | 180.141 | — | — | — | — | 1732 / 1732 / — | model_unavailable |
| ¿Por qué se empaña un espejo después de una ducha? | 129.298 | 0.315 | 110.533 | 98.188 | 18.741 | 1758 / 848 / 95 | generated_unverified |

### Linux · 0.9.3

[Full responses and machine record](evidence/095/linux/093.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 0.013 | — | — | — | — | — | Local, wrong intent |
| Why does a towel dry faster in a breeze? | 180.175 | — | — | — | — | 1815 / 1815 / — | model_unavailable |
| ¿Por qué se empaña un espejo después de una ducha? | 117.151 | 0.384 | 89.702 | 89.268 | 27.327 | 1823 / 830 / 128 | generated_unverified |

### Linux · 0.9.4

[Full responses and machine record](evidence/095/linux/094.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 0.019 | — | — | — | — | — | Local, wrong intent |
| Why does a towel dry faster in a breeze? | 27.787 | 2.973 | 14.214 | 11.111 | 13.507 | 159 / 159 / 110 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 28.568 | 0.158 | 8.558 | 8.381 | 19.945 | 232 / 97 / 141 | generated_unverified |

### Linux · 0.9.5 · 8192/512

[Full responses and machine record](evidence/095/linux/095-matched.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 23.104 | 5.209 | 14.987 | 9.597 | 8.022 | 98 / 98 / 50 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 24.287 | 0.209 | 5.714 | 5.491 | 18.480 | 137 / 63 / 126 | generated_unverified |

### Linux · 0.9.5 · 2048/256

[Full responses and machine record](evidence/095/linux/095-small.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 20.651 | 4.553 | 12.985 | 8.303 | 7.586 | 98 / 98 / 50 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 23.513 | 0.245 | 5.601 | 5.342 | 17.854 | 137 / 63 / 126 | generated_unverified |

### Linux · 0.9.5 · 2048/512

[Full responses and machine record](evidence/095/linux/095-2048-b512.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 21.967 | 7.856 | 15.628 | 7.551 | 6.286 | 98 / 98 / 50 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 26.218 | 0.271 | 5.619 | 5.330 | 20.524 | 137 / 63 / 126 | generated_unverified |

### Linux · 0.9.5 · populated

[Full responses and machine record](evidence/095/linux/095-conversation.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 13.196 | 3.861 | 9.340 | 5.308 | 3.767 | 65 / 65 / 24 | generated_unverified |
| ¿Cómo estás? | 6.885 | 0.256 | 4.096 | 3.823 | 2.777 | 66 / 60 / 23 | generated_unverified |
| I only have a small balcony. What herb could I grow for tea? | 15.003 | 0.168 | 7.022 | 6.839 | 7.937 | 89 / 86 / 53 | generated_unverified |
| Actually it gets just two hours of morning sun. Would that change your choice? | 9.721 | 0.150 | 2.199 | 2.024 | 7.492 | 167 / 26 / 50 | generated_unverified |
| ¿Y si me voy por tres días, cómo la riego? | 31.704 | 0.167 | 18.710 | 18.525 | 12.965 | 249 / 190 / 78 | generated_unverified |
| ¿Qué hace que el pan quede duro al día siguiente? | 17.445 | 0.174 | 1.986 | 1.794 | 15.410 | 92 / 18 / 93 | generated_unverified |
| ¿Me conviene congelarlo o dejarlo en la nevera? | 13.851 | 0.212 | 2.629 | 2.366 | 11.219 | 209 / 25 / 71 | generated_unverified |
| My friend sent a photo. Can you tell the exact location without seeing it? | 25.080 | 0.159 | 18.697 | 18.508 | 6.365 | 304 / 245 / 43 | generated_unverified |
| ¿Y cómo se llama mi vecino? | 41.365 | 0.171 | 33.141 | 32.924 | 8.215 | 420 / 361 / 47 | generated_unverified |

### Linux · 0.9.5 · independent

[Full responses and machine record](evidence/095/linux/095-challenge.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| I have fifteen minutes before a call. What could I do to relax? | 24.766 | 3.384 | 11.694 | 8.203 | 13.015 | 89 / 89 / 81 | generated_unverified |
| Correction, the call starts in two minutes and I must stay at my desk. What fits now? | 14.009 | 0.239 | 3.059 | 2.803 | 10.912 | 199 / 30 / 64 | generated_unverified |
| ¿Y si no quiero cerrar los ojos? | 41.997 | 0.295 | 26.854 | 26.482 | 15.068 | 292 / 233 / 79 | generated_unverified |
| ¿Qué provoca las gotas en la parte de afuera de una botella fría? | 12.458 | 0.167 | 1.860 | 1.671 | 10.562 | 100 / 26 / 82 | generated_unverified |
| ¿Y si el aire está muy seco? | 12.896 | 0.164 | 1.915 | 1.737 | 10.917 | 201 / 20 / 80 | generated_unverified |
| Did I tell you which station my cousin uses? | 25.839 | 0.206 | 19.326 | 19.092 | 6.475 | 299 / 240 / 42 | generated_unverified |

### Windows · Direct Ollama · chat template

[Full responses and machine record](evidence/095/windows/chat.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 24.530 | 1.319 | 2.731 | 1.152 | 21.806 | 18 / — / 223 | stop |
| ¿Por qué se empaña un espejo después de una ducha? | 26.870 | 0.125 | 1.688 | 1.400 | 25.152 | 25 / — / 256 | length |

### Windows · 0.9.4

[Full responses and machine record](evidence/095/windows/094.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 21.576 | 1.341 | 13.455 | 10.117 | 9.783 | 159 / — / 104 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 23.114 | 0.111 | 7.907 | 6.411 | 16.204 | 232 / — / 165 | generated_unverified |

### Windows · 0.9.5

[Full responses and machine record](evidence/095/windows/095.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Why does a towel dry faster in a breeze? | 12.334 | 1.322 | 10.359 | 6.192 | 4.449 | 98 / — / 50 | generated_unverified |
| ¿Por qué se empaña un espejo después de una ducha? | 15.514 | 0.110 | 5.778 | 4.052 | 11.013 | 137 / — / 117 | generated_unverified |

### Windows · 0.9.5 · managed session

[Full responses and machine record](evidence/095/windows/native.json)

| Input | Elapsed s | Load s | First HTTP s | Prefill s | Decode s | Input / new / output | Result |
| --- | --- | --- | --- | --- | --- | --- | --- |
| How are you? | 7.999 | 1.222 | 6.193 | 4.098 | 1.480 | 65 / 65 / 16 | generated_unverified |
| ¿Cómo estás? | 7.139 | 0.104 | 4.574 | 3.781 | 2.137 | 66 / 60 / 23 | generated_unverified |
| I only have a small balcony. What herb could I grow for tea? | 11.492 | 0.106 | 6.339 | 5.458 | 4.790 | 89 / 86 / 50 | generated_unverified |
| Actually it gets just two hours of morning sun. Would that change your choice? | 8.665 | 0.096 | 2.492 | 1.713 | 5.696 | 164 / 26 / 58 | generated_unverified |
| ¿Y si me voy por tres días, cómo la riego? | 22.267 | 0.102 | 14.061 | 12.786 | 8.185 | 254 / 195 / 83 | generated_unverified |
| ¿Qué hace que el pan quede duro al día siguiente? | 10.572 | 0.099 | 1.965 | 1.176 | 8.135 | 92 / 18 / 88 | generated_unverified |
| ¿Me conviene congelarlo o dejarlo en la nevera? | 10.202 | 0.101 | 2.906 | 1.685 | 7.243 | 204 / 25 / 76 | generated_unverified |
| My friend sent a photo. Can you tell the exact location without seeing it? | 21.743 | 0.098 | 16.901 | 16.235 | 4.227 | 304 / 245 / 43 | generated_unverified |
| ¿Y cómo se llama mi vecino? | 29.867 | 0.099 | 25.065 | 24.417 | 4.141 | 420 / 361 / 40 | generated_unverified |

## Windows allocation checks

Single-token probes only. Thread settings are requests. Allocation is from the actual resident model. [Raw inventory](evidence/095/windows/allocation.json)

| Profile | Cold s | Subsequent s | Model bytes | GPU bytes |
| --- | --- | --- | --- | --- |
| cpu4-8192 | 1.530 | 0.295 | 4105380864 | 0 |
| cpu8-8192 | 67.087 | 49.642 | 4105380864 | 0 |
| cpu-auto-8192 | 2.076 | 0.412 | 4105380864 | 0 |
| cpu4-4096 | 1.475 | 0.291 | 3497206784 | 0 |
| cpu4-2048 | 1.366 | 0.385 | 3193119744 | 0 |
| cpu4-batch256 | 1.509 | 0.311 | 4061864960 | 0 |
