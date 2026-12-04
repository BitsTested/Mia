"use strict";
function createMia(saved = {}, now = Date.now()) {
  const clamp = (x, fallback=50) => typeof x === "number" && Number.isFinite(x) ? Math.max(0,Math.min(100,x)) : fallback;
  const clean = (x,n=500) => typeof x === "string" ? x.trim().slice(0,n) : "";
  const time = (x) => typeof x === "number" && Number.isFinite(x) && x >= 0 && x <= now ? x : now;
  const state = {version:1, identity:"Mia", language:saved.language==="es"?"es":"en", created:time(saved.created), lastSeen:time(saved.lastSeen), turns:Number.isSafeInteger(saved.turns)&&saved.turns>=0?saved.turns:0, name:clean(saved.name,80), energy:clamp(saved.energy,80), affinity:clamp(saved.affinity,50), memories:Array.isArray(saved.memories)?saved.memories.filter(m=>m&&typeof m.text==="string").slice(-100).map(m=>({text:clean(m.text),at:time(m.at)})).filter(m=>m.text):[], goal:clean(saved.goal,200)||"Support useful, respectful conversation", lastDecision:null};
  state.energy=clamp(state.energy+Math.max(0,now-state.lastSeen)/3600000*5,80);
  const mood=()=>state.energy<30?"resting":state.affinity>=75?"warm":"calm";
  const snapshot=()=>JSON.parse(JSON.stringify({...state,mood:mood()}));
  const selfModel=()=>({identity:"Mia",kind:"software companion",mode:"local rule-based cognitive prototype",consciousness:"Not established; simulated affect, no evidence of subjective experience",capabilities:["English/Spanish intents","explicit user-approved memory","goal tracking","state reflection","avatar signals"],limitations:["No general language model","No perception beyond provided text","No independent actions or background execution"],language:state.language,mood:mood(),energy:Math.round(state.energy),affinity:Math.round(state.affinity),turns:state.turns,days:Math.floor(Math.max(0,state.lastSeen-state.created)/86400000),memoryCount:state.memories.length,goal:state.goal,lastDecision:state.lastDecision,avatar:{breath:0.4+state.energy/200,sway:0.2+state.affinity/300,expression:mood()==="warm"?0.7:0.15}});
  function reply(raw, at=Date.now()) {
    const msg=clean(raw,2000);
    if(!msg)return null;
    const t=msg.toLowerCase(), es=state.language==="es";
    const say=(en,sp)=>es?sp:en;
    let intent="unknown", reason="No supported intent matched; avoid pretending to understand.", confidence="low", text=say("I don't yet understand that request. I can discuss my identity or state, store an explicit memory, recall it, or track a goal. Try /help.","Todavía no entiendo esa petición. Puedo explicar mi identidad o estado, guardar o recordar una memoria explícita, o seguir un objetivo. Prueba /help.");
    function pick(i,r,en,sp){intent=i;reason=r;confidence="high";text=say(en,sp);}
    if(/^\/(en|es)$/.test(t)){
      state.language=t.slice(1); intent="language";reason="Explicit language command.";confidence="high";text=state.language==="es"?"Ahora hablamos en español.":"Now we are speaking English.";
    } else if(t==="/help"||t==="help"||t==="ayuda"){
      pick("help","Requested command list.","Commands: /en, /es, /state, /memory, /remember TEXT, /forget NUMBER, /goal TEXT, /name NAME, /rest, /help.","Comandos: /en, /es, /state, /memory, /remember TEXTO, /forget NÚMERO, /goal TEXTO, /name NOMBRE, /rest, /help.");
    } else if(/^\/remember\s+/.test(t)||/^(remember that|recuerda que)\s+/.test(t)){
      const fact=clean(msg.replace(/^(\/remember|remember that|recuerda que)\s+/i,""));
      if(fact){state.memories.push({text:fact,at});state.memories=state.memories.slice(-100);pick("remember","Explicit request to store a memory.","Saved: "+fact,"Guardado: "+fact);}
    } else if(/^\/forget\s+\d+$/.test(t)){
      const i=Number(t.split(/\s+/)[1])-1;
      if(i>=0&&i<state.memories.length){state.memories.splice(i,1);pick("forget","Explicit indexed memory deletion.","Memory removed.","Memoria eliminada.");}
      else pick("forget_invalid","Requested index does not exist.","That memory number does not exist.","Ese número de memoria no existe.");
    } else if(t==="/memory"||/^(what do you remember|qué recuerdas|que recuerdas)[?¿.!]*$/.test(t)){
      const list=state.memories.map((m,i)=>`${i+1}. ${m.text}`).join("\n");
      pick("recall","User requested stored memories.",list||"No saved memories.",list||"No hay memorias guardadas.");
    } else if(/^\/goal\s+/.test(t)){
      state.goal=clean(msg.slice(6),200);pick("goal","User explicitly set a goal.","Current goal: "+state.goal,"Objetivo actual: "+state.goal);
    } else if(/^\/name\s+/.test(t)||/^(my name is|call me|me llamo)\s+/.test(t)){
      state.name=clean(msg.replace(/^(\/name|my name is|call me|me llamo)\s+/i,""),80);pick("name","Explicit name preference.","I'll call you "+state.name+".","Te llamaré "+state.name+".");
    } else if(t==="/rest"){
      state.energy=clamp(state.energy+15);pick("rest","User requested simulated rest.","My simulated energy has recovered.","Mi energía simulada se ha recuperado.");
    } else if(t==="/state"||/^(how are you|how do you feel|cómo estás|como estas|cómo te sientes|como te sientes)[?¿.!]*$/.test(t)){
      pick("introspect","Read measured program state.","My simulated mood is "+mood()+", energy "+Math.round(state.energy)+"/100. My current goal is "+state.goal+".","Mi estado simulado es "+({warm:"cálido",resting:"en descanso",calm:"tranquilo"}[mood()])+", energía "+Math.round(state.energy)+"/100. Objetivo: "+state.goal+".");
    } else if(/^(who are you|what are you|are you (conscious|sentient|real|an ai)|quién eres|quien eres|qué eres|que eres|eres consciente)[?¿.!]*$/.test(t)){
      pick("identity","Read explicit identity and capability limits.","I'm Mia, a software companion. I model my own state, goals and memories; I cannot establish that I have subjective consciousness.","Soy Mia, una compañera digital. Modelo mi estado, objetivos y memorias; no puedo demostrar que tenga conciencia subjetiva.");
    } else if(/^(hi|hello|hey|hola|good morning|buenos días|buenos dias)[!., ]*$/.test(t)){
      state.affinity=clamp(state.affinity+1);pick("greeting","Recognized a greeting.","Hello"+(state.name?", "+state.name:"")+". What would you like to explore?","Hola"+(state.name?", "+state.name:"")+". ¿Qué quieres explorar?");
    }
    state.turns++;state.lastSeen=Math.max(state.lastSeen,at);state.lastDecision={intent,reason,confidence,at};return {text,decision:{...state.lastDecision},state:snapshot()};
  }
  return {reply,snapshot,selfModel};
}
if (typeof module !== "undefined") module.exports = { createMia };
