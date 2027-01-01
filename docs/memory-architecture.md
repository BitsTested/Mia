# Local cognitive and memory architecture

Project Mia keeps current private records in `~/.mia/mind.sqlite3` (Owner and the profile registry) and `~/.mia/profiles/<profile-id>.sqlite3` (each other profile). Keeping these paths lets the owner's installed 0.7.2 build continue to see current private memories and preferences after a source rollback. Shared records live in `~/.mia/memory/general/memory.sqlite3`. Ollama, Whisper and neural voice files keep their current locations.

- **Profile memory.** The original SQLite record IDs and text remain authoritative. The adjacent `memory_metadata` table records scope, source profile ID, parsed subject, relationship, value, exact source statement, provenance and verification status. Times use SQLite UTC. Legacy dates are unknown and remain empty. A correction keeps the ID, indexes the corrected source statement and clears outdated conversational evidence. Forgetting removes both rows.
- **General memory.** The Owner role explicitly authorizes additions and removal. Ordinary conversations, private memory migrations and new profiles never promote private records to the shared store. Other profiles can read it. Shared facts are operator testimony until verified separately.
- **Working memory.** At most 24 turns live in RAM. Exact typed preferences and recent explicitly named referents can be used for follow-up questions. A new chat, profile change or explicit correction clears those references. An unresolved third-person reference asks for a name.
- **Learning memory.** Profile-specific lessons, feedback, assessments of answer evidence, verified-rule outcomes, and recurring gaps stay in the existing learning tables. No changes are made to model weights.

The selected profile gives an operator context. It does not authenticate the person talking. “I am your creator” represents a claim from the selected profile about MIA's origin. “My”, “your”, and “his/her” preferences have different subjects. English and Spanish exact preference questions support color, food, drink and book. Contradictory stored values require clarification. Other questions use bounded lexical and bilingual-alias retrieval and the local language model when configured.

## Speak or type

- “Remember that my favorite color is blue.” / “Recuerda que mi color favorito es azul.”
- “Which color do I prefer?” / “¿Cuál es mi color favorito?”
- “Replace the memory ‘my favorite color is blue’ with ‘my favorite color is green’.” Use straight or curly double quotes in the application. Spanish uses “Reemplaza el recuerdo … por …”.
- “Correct this saved fact: My favorite color is green.” / “Corrige este dato guardado: mi color favorito es verde.” Include the colon or a pause transcribed as a comma. The subject and type identify the fact in the active profile, so the old wording is optional. This resolves conflicting private values for that field. It supports saved preferences for a specified subject and the operator's saved name or birthday. Use the quoted replacement for other private statements. A correction counts as operator testimony and is available after restarting.
- “Forget that my favorite color is green.” / “Olvida que mi color favorito es verde.”
- Owner only. “Remember for everyone that the project owner and ChatGPT collaborated in your creation.” / “Recuerda para todos que el propietario del proyecto y ChatGPT colaboraron en tu creación.” Later ask “Who created you?” or “¿Quién colaboró en tu creación?”
- “Show shared memories”, “What do we know about the project?” and “Forget shared memory …” access the shared scope. Supply the exact shared statement for deletion.
- Owner only. “Confirm that profiles \"Profile A\" and \"Profile B\" belong to the same person.” This records an assertion in the local registry without combining their data or permissions.

## Migration, backup and source rollback

1. Close any older MIA process. The first desktop or default headless launch of this build takes SQLite snapshots of all existing profile databases and the shared database, if present, before activating metadata. If a source database fails integrity checking, initialization stops and leaves the original files in place.
2. The new snapshot directory is `~/.mia/backups/memory-migration/<timestamp>`. Check it for the Owner snapshot and the UUID-named family snapshots under `profiles/`. A new installation can have no prior databases to copy.
3. Starting the same build again does not repeat successful migration. Older records are indexed on opening each profile. Restart after using an older client so MIA can discover any records that client edited.
4. Rolling back application files continues to use the same private databases. Shared facts remain on disk until the newer application can read them again. A data restore is a separate operation. Before restoring a verified snapshot, close MIA and save a fresh backup of current databases so that newer facts can be recovered.
