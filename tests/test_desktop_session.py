import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from mia_desktop_session import DesktopSession
from mia_voice import Transcript

class Model:
    def answer(self,message,context):
        self.context=context
        return "Test neural answer"

class Speech:
    def __init__(self):
        self.model=None
        self.device=None
        self.records=0
    def microphones(self):
        return [(5,"Realtek"),(6,"Realtek")]
    def load(self,download=False):
        if download:
            raise AssertionError("No download allowed")
        self.model=object()
    def record(self,seconds,progress=None,stop=None):
        if progress:
            for remaining in range(seconds,0,-1):
                progress(f'Listening — speak now · {remaining}s')
        self.records+=1
        return None
    def transcribe(self,audio,language):
        return Transcript("Hola MIA","es",0.5,("MIA",))

class TouchInputTests(unittest.TestCase):
    def test_bilingual_gesture_candidates(self):
        from mia_touch_keyboard import swipe_candidates
        self.assertEqual(swipe_candidates("helo")[0], "hello")
        self.assertEqual(swipe_candidates("pana")[0], "pana")
        self.assertIn("chévere", swipe_candidates("chevere"))
        self.assertIn("jawn", swipe_candidates("jawn"))
        self.assertEqual(swipe_candidates(""), [])
        self.assertEqual(swipe_candidates("zzz"), [])
        self.assertEqual(swipe_candidates("helo", limit=1), ["hello"])

    def test_keyboard_overlay_avoids_avatar_when_room_exists(self):
        from mia_touch_keyboard import keyboard_position
        self.assertEqual(keyboard_position((10,600),(480,240),(1280,720)),(10,352))
        # Original anchor would overlap the avatar; move to its left.
        avatar=(700,260,900,620)
        x,y=keyboard_position((580,620),(480,240),(1280,720),avatar)
        self.assertTrue(x+480<=avatar[0] or x>=avatar[2] or y+240<=avatar[1] or y>=avatar[3])
        x,y=keyboard_position((700,600),(600,350),(640,420),(100,0,600,420))
        self.assertTrue(0<=x<=40 and 0<=y<=70)

    def test_keyboard_uses_secondary_monitor_coordinates_and_work_area(self):
        from mia_touch_keyboard import keyboard_position
        # A secondary monitor can sit left of the Ally at negative coordinates.
        work=(-1920,0,0,1040)
        avatar=(-500,250,-200,900)
        entry=(-1800,960,-600,1000)
        x,y=keyboard_position((-1800,960),(480,280),work,avatar,entry)
        self.assertTrue(-1920<=x and x+480<=0 and 0<=y and y+280<=1040)
        self.assertTrue(x+480<=avatar[0] or x>=avatar[2] or y+280<=avatar[1] or y>=avatar[3])
        # Taskbar work area on the monitor to the right of the built-in panel.
        work=(1280,0,3200,1000)
        x,y=keyboard_position((1350,950),(480,280),work)
        self.assertTrue(1280<=x and x+480<=3200 and 0<=y and y+280<=1000)

    def test_external_keyboard_transport_classification(self):
        from mia_touch_keyboard import keyboard_is_external
        for ids,labels in [
            ([r"HID\VID_1234&PID_5678",r"USB\VID_1234&PID_5678"],["HID Keyboard Device"]),
            ([r"HID\VID_1234",r"BTHENUM\DEV_1234"],["Bluetooth Keyboard"]),
            ([r"HID\VID_1234",r"BTHLEDEVICE\DEV_1234"],["Wireless Keyboard"]),
        ]:
            self.assertTrue(keyboard_is_external(ids,labels))
        for ids,labels in [
            ([],[]),
            ([r"ACPI\PNP0303"],["Internal Keyboard"]),
            ([r"ROOT\RDP_KBD"],["Remote Desktop Keyboard"]),
            ([r"HID\VID_1234",r"USB\VID_1234"],["ROG Ally Gamepad"]),
            ([r"HID\VID_1234",r"USB\VID_1234"],["Virtual Keyboard"]),
        ]:
            self.assertFalse(keyboard_is_external(ids,labels))

    def test_external_keyboard_probe_refreshes_after_hotplug(self):
        from mia_touch_keyboard import external_keyboard_present
        with patch("mia_touch_keyboard.sys.platform","win32"),patch("mia_touch_keyboard._raw_keyboard_paths",side_effect=[(),("device",),()]),patch("mia_touch_keyboard._keyboard_ancestry",return_value=([r"USB\VID_1234"],["USB Keyboard"])):
            self.assertFalse(external_keyboard_present())
            self.assertTrue(external_keyboard_present())
            self.assertFalse(external_keyboard_present())
        with patch("mia_touch_keyboard.sys.platform","win32"),patch("mia_touch_keyboard._raw_keyboard_paths",side_effect=OSError("unavailable")):
            self.assertFalse(external_keyboard_present())

    def test_controller_navigation_edges_and_stick_deadzone(self):
        from mia_touch_keyboard import controller_actions
        mask, actions = controller_actions(0x1008, 0)
        self.assertEqual(actions, ["right", "select"])
        self.assertEqual(controller_actions(0x1008, mask)[1], [])
        self.assertEqual(controller_actions(0, 0, lx=-20000)[1], ["left"])
        self.assertEqual(controller_actions(0, 0, ly=20000)[1], ["up"])
        self.assertEqual(controller_actions(0, 0, lx=2000)[1], [])
        self.assertEqual(controller_actions(0x2000, 0)[1], ["backspace"])
        self.assertEqual(controller_actions(0x4000, 0)[1], ["space"])
        self.assertEqual(controller_actions(0x8000, 0)[1], ["hide"])
        self.assertEqual(controller_actions(0x0100, 0)[1], ["cursor_left"])
        self.assertEqual(controller_actions(0x0200, 0)[1], ["cursor_right"])
        self.assertEqual(controller_actions(0x0100, 0x0100)[1], [])

    def test_controller_second_slot_and_b_x_edges(self):
        from mia_touch_keyboard import controller_edges
        from types import SimpleNamespace
        pad=lambda buttons: SimpleNamespace(buttons=buttons,lx=0,ly=0)
        masks,actions=controller_edges([(0,pad(0)),(2,pad(0))],{})
        self.assertEqual(actions,[])
        masks,actions=controller_edges([(0,pad(0)),(2,pad(0x2000))],masks)
        self.assertEqual(actions,["backspace"])
        masks,actions=controller_edges([(0,pad(0)),(2,pad(0x2000))],masks)
        self.assertEqual(actions,[])
        masks,actions=controller_edges([(0,pad(0)),(2,pad(0x4000))],masks)
        self.assertEqual(actions,["space"])
        masks,actions=controller_edges([(0,pad(0)),(1,pad(0x4000))],masks)
        self.assertEqual(actions,[])  # Do not replay a held button on hotplug.

    def test_key_geometry_while_popup_has_capture(self):
        from mia_touch_keyboard import key_at_position
        from types import SimpleNamespace
        key=lambda x,y: SimpleNamespace(winfo_rootx=lambda:x,winfo_rooty=lambda:y,
                                        winfo_width=lambda:20,winfo_height=lambda:20)
        left,right=key(-100,10),key(-78,10)
        self.assertIs(key_at_position([left,right],-90,20),left)
        self.assertIs(key_at_position([left,right],-70,20),right)
        self.assertIsNone(key_at_position([left,right],-79,20))

    def test_prefix_predictions_and_tolerant_swipe(self):
        from mia_touch_keyboard import prefix_candidates, swipe_candidates
        self.assertIn("hello",prefix_candidates("hel"))
        self.assertIn("memoria",prefix_candidates("memo",limit=10))
        self.assertIn("chévere",prefix_candidates("chev"))
        self.assertEqual(prefix_candidates("/"),[])
        self.assertIn("hello",swipe_candidates("xelo"))


class DesktopSessionTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.path=Path(self.tmp.name)/"mind.sqlite3"
        self.speech=Speech()
        self.model=Model()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.progress=[]
    def tearDown(self):
        self.session.close()
        self.tmp.cleanup()

    def test_claude_english_greeting_uses_preview_only_without_fallback(self):
        from mia_neural_voice import CLAUDE_ENGLISH_PREVIEW, CLAUDE_ENGLISH_PREVIEW_TEXT

        greeting = {"text": CLAUDE_ENGLISH_PREVIEW_TEXT, "speak": True, "language": "en"}
        self.session.choose_voice("Claude", False, self.progress.append, regional=False)
        previous_wave = {"key": ("Earlier reply", "Dora", "en"), "audio": b"previous"}
        self.session.audio_cache.update(previous_wave)
        with patch("mia_desktop_session.speak_neural", side_effect=[None, True]) as neural, \
                patch("mia_desktop_session.speak_local") as fallback:
            self.assertFalse(self.session.say(dict(greeting, audition=True, audition_voice="Claude")))
            preview = neural.call_args
            self.assertEqual(preview.args, (CLAUDE_ENGLISH_PREVIEW_TEXT, "Claude", "en"))
            self.assertEqual(preview.kwargs["preview"], CLAUDE_ENGLISH_PREVIEW)
            self.assertIsNone(preview.kwargs["cache"])
            self.assertEqual(self.session.audio_cache, previous_wave)
            fallback.assert_not_called()
            self.assertTrue(self.session.say(greeting))
            self.assertEqual(neural.call_args.args, (CLAUDE_ENGLISH_PREVIEW_TEXT, "Dora", "en"))
            self.assertNotIn("preview", neural.call_args.kwargs)

    def test_regional_claude_english_is_profile_scoped_and_uses_claude(self):
        self.session.choose_voice("Claude",False,self.progress.append)
        with self.session.mind.db:
            self.session.mind.db.execute("INSERT INTO desktop_preferences VALUES ('regional_voice','false')")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertTrue(self.session.preferences()["regional_voice"])
        reply = {"text":"Let's order the tickets by date.","language":"en","speak":True}
        with patch("mia_desktop_session.speak_neural",return_value=True) as neural:
            self.assertTrue(self.session.say(reply))
            self.assertEqual(neural.call_args.args,(reply["text"],"Claude","en"))
            self.assertIs(neural.call_args.kwargs["regional"],True)
        self.session.create_profile("Voice trial guest")
        self.assertTrue(self.session.preferences()["regional_voice"])
        self.session.set_regional_voice(False)
        self.session.switch_profile("owner")
        self.assertTrue(self.session.preferences()["regional_voice"])
        self.assertEqual(self.session.preferences()["voice"],"Claude")
        self.session.set_regional_voice(False)
        with patch("mia_desktop_session.speak_neural",return_value=True) as neural:
            self.assertTrue(self.session.say(reply))
            self.assertEqual(neural.call_args.args,(reply["text"],"Dora","en"))
        self.assertEqual(self.session.preferences()["voice"], "Claude")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertFalse(self.session.preferences()["regional_voice"])

    def test_profiles_isolate_memory_context_and_settings(self):
        self.session.rename_profile("Alex")
        self.session.respond("MIA, memorize this: I prefer blue.",self.progress.append)
        self.session.configure("en",True,"5: Realtek")
        self.session.respond("/chat Explain blue",self.progress.append)
        self.assertEqual(self.model.context["active_operator_profile"],"Alex")
        self.session.create_profile("Taylor")
        self.assertEqual(self.session.mind.state()["memory_count"],0)
        self.assertFalse(self.session.preferences()["spoken"])
        self.assertIn("Taylor",self.session.respond("Who am I?",self.progress.append)["text"])
        self.session.respond("MIA, memorize this: I prefer red.",self.progress.append)
        self.session.respond("/chat Explain red",self.progress.append)
        self.assertEqual(self.model.context["active_operator_profile"],"Taylor")
        self.assertNotIn("I prefer blue.",str(self.model.context))
        self.session.switch_profile("owner")
        self.assertIn("blue",self.session.respond("/memory",self.progress.append)["text"])
        self.assertNotIn("red",self.session.respond("/memory",self.progress.append)["text"])
        self.assertTrue(self.session.preferences()["spoken"])
        self.assertEqual(self.session.mind.session_turns,[])
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        key=next(p["id"] for p in self.session.profiles() if p["name"]=="Taylor")
        self.session.switch_profile(key)
        self.assertIn("red",self.session.respond("/memory",self.progress.append)["text"])

    def test_switch_discards_pending_speech_and_memory_request(self):
        self.session.respond("MIA memorize this",self.progress.append)
        self.session.listen(self.progress.append)
        self.session.create_profile("Taylor")
        with self.assertRaises(ValueError):
            self.session.confirm("Hola",self.progress.append)
        self.session.respond("An ordinary statement",self.progress.append)
        self.assertEqual(self.session.mind.state()["memory_count"],0)
        self.session.switch_profile("owner")
        self.assertFalse(self.session.mind.awaiting_memory)

    def test_translation_uses_target_language_for_audio_without_changing_preferences(self):
        self.session.configure("en", True, None)
        self.session.respond("Can you remember this?", self.progress.append)
        self.assertTrue(self.session.mind.awaiting_memory)
        with patch.object(self.model, "answer", return_value="¡Buenísimo, pana!"):
            reply = self.session.respond("MIA: Say in casual Venezuelan Spanish: That's great, pal!", self.progress.append)
        self.assertEqual(reply["language"], "es")
        self.assertTrue(reply["speak"])
        self.assertFalse(self.session.mind.awaiting_memory)
        self.assertEqual(self.session.mind.state()["memory_count"], 0)
        self.assertEqual(self.session.mind.language, "en")
        self.session.configure("es", True, None)
        self.session.respond("Hablemos en español.", self.progress.append)
        self.session.respond("¿Puedes recordar esto?", self.progress.append)
        self.assertTrue(self.session.mind.awaiting_memory)
        with patch.object(self.model, "answer", return_value="Don't send it yet."):
            reply = self.session.respond("Por favor, traduce al inglés: Todavía no lo mandes.", self.progress.append)
        self.assertEqual(reply["language"], "en")
        self.assertEqual(self.session.mind.state()["memory_count"], 0)
        self.assertEqual(self.session.mind.language, "es")
        self.assertEqual(self.session.preferences()["language"], "es")
        with patch.object(self.model, "answer", side_effect=ConnectionError):
            reply = self.session.respond("Traduce al inglés: Aún no llegó.", self.progress.append)
        self.assertEqual(reply["language"], "es")
        self.assertIn("modelo de lenguaje local", reply["text"])

    def test_no_recording_or_download_at_launch(self):
        self.assertEqual(self.speech.records,0)
        self.assertIsNone(self.speech.model)
        self.assertTrue(self.session.preferences()["spoken"])
        self.session.configure("auto",False,None)
        self.assertFalse(self.session.respond("Hello",self.progress.append)["speak"])

    def test_keyboard_mode_defaults_persists_and_is_profile_specific(self):
        self.assertEqual(self.session.preferences()["keyboard_mode"],"automatic")
        self.session.configure("auto",True,None,"manual")
        self.session.configure("es",True,None)
        self.assertEqual(self.session.preferences()["keyboard_mode"],"manual")
        with self.assertRaises(ValueError):
            self.session.configure("auto",True,None,"unknown")
        self.session.create_profile("Keyboard tester")
        self.assertEqual(self.session.preferences()["keyboard_mode"],"automatic")
        self.session.configure("auto",False,None,"always")
        self.session.switch_profile("owner")
        self.assertEqual(self.session.preferences()["keyboard_mode"],"manual")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertEqual(self.session.preferences()["keyboard_mode"],"manual")
        key=next(p["id"] for p in self.session.profiles() if p["name"]=="Keyboard tester")
        self.session.switch_profile(key)
        self.assertEqual(self.session.preferences()["keyboard_mode"],"always")

    @patch("mia_desktop_session.enabled_outfits", return_value=("gym","business-navy","sleep-set"))
    def test_completed_outfit_persists_in_each_profile(self, _enabled_outfits):
        self.assertEqual(self.session.outfit(), "gym")
        self.session.set_outfit("business-navy")
        self.session.respond("new chat", self.progress.append)
        self.assertEqual(self.session.outfit(), "business-navy")
        self.session.create_profile("Taylor")
        self.assertEqual(self.session.outfit(), "gym")
        self.session.set_outfit("sleep-set")
        key = self.session.active_profile
        self.session.close()
        self.session = DesktopSession(self.path, self.model, self.speech)
        self.assertEqual(self.session.outfit(), "business-navy")
        self.session.switch_profile(key)
        self.assertEqual(self.session.outfit(), "sleep-set")
        with self.assertRaises(ValueError):
            self.session.set_outfit("incomplete")
        self.assertEqual(self.session.outfit(), "sleep-set")
    def test_rejected_wardrobe_cannot_be_selected_and_old_preference_survives(self):
        from mia_character import enabled_outfits, OUTFITS
        self.assertEqual(enabled_outfits(), ("gym",))
        with self.session.mind.db:
            self.session.mind.db.execute("INSERT INTO desktop_preferences VALUES('outfit',?) ON CONFLICT(key) DO UPDATE SET value=excluded.value", ('"business-navy"',))
        self.assertEqual(self.session.outfit(), "gym")
        for outfit in OUTFITS:
            if outfit != "gym":
                with self.assertRaises(ValueError):
                    self.session.set_outfit(outfit)
        for request in ("Wear Charcoal suit", "Ponte blusa y falda", "take a shower", "shuffle your wardrobe", "change into gym attire"):
            result=self.session.respond(request,self.progress.append)
            self.assertIsNone(result["wardrobe"])
            self.assertEqual(self.session.outfit(),"gym")
        self.assertEqual(self.session.mind.db.execute("SELECT value FROM desktop_preferences WHERE key='outfit'").fetchone()[0], '"business-navy"')

    def test_shared_database_and_settings_persist(self):
        self.session.respond("Remember that the test color is blue",self.progress.append)
        self.session.configure("es",True,"5: Realtek")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertIn("blue",self.session.respond("/memory",self.progress.append)["text"])
        self.assertEqual(self.session.preferences(),{"language":"es","spoken":True,"microphone":"5: Realtek",
                                                     "voice":"Dora","keyboard_mode":"automatic","regional_voice":True,"speech_rate":"1×"})
    def test_compound_identity_questions_stay_in_active_profile(self):
        self.session.respond("Remember that my name is Alex.",self.progress.append)
        self.session.respond("Remember that my birthday is June 12, 1994.",self.progress.append)
        question="What is my birthday? Who am I? Who are you?"
        with patch.object(self.model,"answer",side_effect=AssertionError("Identity must not call Qwen")):
            reply=self.session.respond(question,self.progress.append)["text"]
            self.assertIn("Your saved birthday is June 12, 1994",reply)
            self.assertIn("your name is Alex",reply)
            self.assertIn("I'm MIA",reply)
            self.session.create_profile("Taylor")
            reply=self.session.respond(question,self.progress.append)["text"]
            self.assertNotIn("June 12, 1994",reply)
            self.assertNotIn("Alex",reply)
            self.assertIn("Taylor profile",reply)
            self.assertIn("I'm MIA",reply)
            self.session.switch_profile("owner")
            self.assertIn("June 12, 1994",self.session.respond(question,self.progress.append)["text"])

    def test_canonical_character_and_animation_snapshot(self):
        from mia_awareness import CHARACTER_IDENTITY
        self.assertEqual(CHARACTER_IDENTITY["age"],35)
        self.assertTrue(CHARACTER_IDENTITY["age_fixed"])
        self.session.mind.awareness.observe_render_state(
            {"outfit":"gym","clip":"right","frame":2,"artwork":"gym-gba"})
        with patch.object(self.model,"answer",side_effect=AssertionError("Character facts should not require Qwen")):
            identity=self.session.respond("How old are you?",self.progress.append)["text"]
            self.assertIn("35",identity)
            self.assertIn("Venezuelan",identity)
            self.assertIn("never increases",identity)
            self.assertIn("35",self.session.respond("¿Cuántos años tienes?",self.progress.append)["text"])
            animation=self.session.respond("What frame are you displaying?",self.progress.append)["text"]
            self.assertIn("right",animation)
            self.assertIn("3",animation)
            self.assertIn("not visually interpret",animation)
        context=self.session.mind.awareness.context()
        self.assertEqual(context["animation_snapshot"]["frame"],2)
        self.session.mind.awareness.observe_render_state({"outfit":"gym","clip":"right","frame":999})
        self.assertIsNone(self.session.mind.awareness.context()["animation_snapshot"])
        self.session.mind.awareness.observe_render_state({"outfit":"gym","clip":"curls","frame":2})
        self.assertIsNone(self.session.mind.awareness.context()["animation_snapshot"])
        self.session.create_profile("Character test")
        self.assertEqual(self.session.mind.awareness.context()["character_identity"]["age"],35)
        self.assertIsNone(self.session.mind.awareness.context()["animation_snapshot"])

    def test_completed_avatar_activity_and_holiday(self):
        from mia_avatar_context import calendar_context, completed_activity
        from datetime import date
        a=self.session.mind.awareness
        for clip,source,word in (("lateral_raises","gym-arm-approved","shoulder"),
                                 ("squats","gym-exercises","glutes and quads"),
                                 ("cycling","gym-exercises","bike"),
                                 ("left","gym-gba","walk")):
            event={"clip":clip,"artwork":source,"outfit":"gym","cycles":1}
            a.observe_render_state({"outfit":"gym","clip":"idle","frame":0,
                                    "artwork":"gym-gba","last_completed_activity":event})
            with patch.object(self.model,"answer",side_effect=AssertionError("Activity needs no inference")):
                text=self.session.respond("What did you just finish doing?",self.progress.append)["text"]
                self.assertIn(word,text)
            self.assertEqual(a.context()["last_completed_activity"]["clip"],clip)
            self.assertIsNone(completed_activity(dict(event,cycles=0)))
        self.assertIsNone(completed_activity({"clip":"jogging","artwork":"gym-gba","outfit":"gym","cycles":1}))
        self.assertEqual(calendar_context(date(2026,12,25))["today"]["en"],"Christmas Day")
        self.assertEqual(calendar_context(date(2026,11,26))["today"]["en"],"Thanksgiving")
        self.assertIsNone(calendar_context(date(2026,12,4))["today"])
        self.session.create_profile("Activity isolation")
        self.assertIsNone(self.session.mind.awareness.context()["last_completed_activity"])

    def test_local_device_and_reported_city_grounded_without_inference(self):
        from mia_awareness import describe_host
        host=describe_host("Windows","ASUSTeK COMPUTER INC.","ROG Xbox Ally RC73YA_RC73YA","fixture","AMD64",8)
        self.assertEqual(host["device"],"ASUS ROG Xbox Ally (2025, Z2 A)")
        self.assertEqual(describe_host("Linux","Valve","Jupiter","fixture","x86_64",8)["device"],"Valve Steam Deck LCD")
        self.assertEqual(describe_host("Linux","Valve","Galileo","fixture","x86_64",8)["device"],"Valve Steam Deck OLED")
        self.session.mind.awareness.configure_host(host)
        power={"battery_percent":67,"external_power":False,"ram_bytes":16*2**30,"available_ram_bytes":9*2**30}
        with patch("mia_awareness.device_status",return_value=power),patch.object(self.model,"answer",side_effect=AssertionError("Local device query should not need Qwen")):
            answer=self.session.respond("MIA do you know where you physically are located and what device you run from?",self.progress.append)["text"]
            self.assertIn("ROG Xbox Ally",answer)
            self.assertIn("GPS",answer)
            self.assertIn("67%",self.session.respond("What is your battery percentage?",self.progress.append)["text"])
            power["battery_percent"]=63
            self.assertIn("63%",self.session.respond("What is your battery percentage?",self.progress.append)["text"])
            self.session.respond("/location Philadelphia, Pennsylvania",self.progress.append)
            self.assertIn("Philadelphia",self.session.respond("Where are you physically?",self.progress.append)["text"])
            self.session.respond("/location clear",self.progress.append)
            self.assertIsNone(self.session.mind.awareness.location())
            self.session.respond("/location Philadelphia, Pennsylvania",self.progress.append)
        self.session.create_profile("Device test")
        self.assertIsNone(self.session.mind.awareness.location())
        self.session.switch_profile("owner")
        self.assertEqual(self.session.mind.awareness.location()["city"],"Philadelphia, Pennsylvania")
        self.session.close()
        self.session=DesktopSession(self.path,self.model,self.speech)
        self.assertEqual(self.session.mind.awareness.location()["city"],"Philadelphia, Pennsylvania")

    def test_selected_text_file_is_read_only_and_not_memory(self):
        # Portable synthetic input; no private file data or network access.
        path=self.path.parent/"synthetic.txt"
        path.write_text("ZELPANO-TEST-314",encoding="utf-8")
        reply=self.session.read_selected_file(path,"What code is in this file?",self.progress.append)
        self.assertFalse(reply["speak"])
        self.assertFalse(reply["replayable"])
        self.assertEqual(self.model.context["selected_file"]["text"],"ZELPANO-TEST-314")
        self.assertEqual(self.session.mind.state()["memory_count"],0)
        self.assertEqual(self.session.mind.state()["session_turn_count"],0)
        self.assertEqual(path.read_text(encoding="utf-8"),"ZELPANO-TEST-314")
        path.write_text("a"*6001,encoding="utf-8")
        with self.assertRaises(ValueError):
            self.session.read_selected_file(path,"Read this.",self.progress.append)
        bad=path.with_suffix(".exe")
        bad.write_bytes(b"fake")
        with self.assertRaises(ValueError):
            self.session.read_selected_file(bad,"Read this.",self.progress.append)

    def test_reported_ammunition_animation_error_and_avatar_awareness(self):
        raw="Actually, you do have an ammunition, you have an avatar that displays with your loading, and when you talk, did you not know that?"
        with patch.object(self.speech,"transcribe",return_value=Transcript(raw,"en",.99,())):
            review=self.session.listen(self.progress.append)
        self.assertEqual(review["original"],raw)
        self.assertEqual(review["suggestion"],raw.replace("ammunition","animation"))
        self.assertTrue(review["interface_suggested"])
        self.assertFalse(review["model_suggested"])
        self.assertEqual(self.session.mind.state()["memory_count"],0)
        with patch.object(self.model,"answer",side_effect=AssertionError("Avatar fact should not require inference")):
            reply=self.session.confirm(review["suggestion"],self.progress.append)
            self.assertIn("illustrated avatar",reply["text"])
            self.assertIn("full-body",reply["text"])
            self.assertNotIn("physical body",reply["text"])
            self.assertIn("avatar",self.session.respond("Do you have an avatar?",self.progress.append)["text"])
            self.assertIn("avatar",self.session.respond("¿Tienes un avatar?",self.progress.append)["text"])
        self.assertEqual(self.session.mind.state()["memory_count"],0)
        self.assertTrue(self.session.mind.awareness.context()["visual_interface"]["avatar_available"])
        self.session.create_profile("Visual test")
        self.assertTrue(self.session.mind.awareness.context()["visual_interface"]["avatar_available"])

    def test_avatar_context_reaches_neural_adapter_without_persisting_as_memory(self):
        self.session.respond("/chat Tell me about your interface",self.progress.append)
        visual=self.model.context["self_model"]["visual_interface"]
        self.assertEqual(visual["frontend"],"native desktop")
        self.assertTrue(visual["avatar_available"])
        self.assertIn("speaking",visual["animations"])
        self.assertNotIn("exercise",visual["animations"])
        self.assertEqual(self.session.mind.state()["memory_count"],0)

    def test_transcript_confirmation_and_progress(self):
        self.session.configure("es",True,"5: Realtek")
        review=self.session.listen(self.progress.append)
        self.assertEqual(review["original"],"Hola MIA")
        self.assertEqual(review["uncertain"],["MIA"])
        self.assertEqual(self.speech.device,5)
        self.assertEqual(self.session.mind.state()["decisions_recorded"],0)
        reply=self.session.confirm("Hola",self.progress.append)
        self.assertIn("Hola",reply["text"])
        self.assertEqual(reply["language"],"es")
        self.assertTrue(reply["speak"])
        self.assertIn("MIA is thinking...",self.progress)
        self.assertEqual([p for p in self.progress if p.startswith("Listening")], [f"Listening — speak now · {i}s" for i in range(20,0,-1)])

    def test_bilingual_natural_memory_edits_and_recall_after_restart(self):
        def respond(text):
            return self.session.respond(text, self.progress.append)["text"]

        respond("Remember that my favorite beverage is hibiscus tea.")
        respond("Remember that your favorite beverage is coffee.")
        respond("new chat")
        self.session.close()
        self.session = DesktopSession(self.path, self.model, self.speech)
        answer = respond("¿Qué sabes de mi bebida favorita?")
        self.assertIn("hibiscus tea", answer)
        self.assertNotIn("coffee", answer)
        self.assertIn("coffee", respond("What do you know about your favourite drink?"))
        self.assertIn("Corregí", respond('Reemplaza el recuerdo "my favorite beverage is hibiscus tea" por "my favorite beverage is lemonade".'))
        self.assertIn("lemonade", respond("¿Qué sabes de mi bebida favorita?"))
        self.assertNotIn("hibiscus", respond("¿Qué sabes de mi bebida favorita?"))
        self.assertIn("exact wording", respond("Forget that my favorite beverage"))
        self.assertIn("lemonade", respond("What do you know about my favourite drink?"))
        self.assertIn("Eliminé", respond("Olvida que my favorite beverage is lemonade."))
        self.assertNotIn("lemonade", respond("What do you know about my favourite drink?"))
        self.assertIn("coffee", respond("What do you know about your favourite drink?"))
        self.session.create_profile("Taylor")
        self.assertNotIn("coffee", respond("What do you know about your favourite drink?"))
    def test_discard_and_command_protection(self):
        self.session.listen(self.progress.append)
        self.session.discard()
        with self.assertRaises(ValueError):
            self.session.confirm("Hola",self.progress.append)
        self.session.listen(self.progress.append)
        with self.assertRaises(ValueError):
            self.session.confirm("/remember forbidden",self.progress.append)
        self.assertEqual(self.session.mind.state()["memory_count"],0)
    def test_missing_saved_microphone_does_not_record(self):
        self.session.configure("auto",False,"5: Realtek")
        self.speech.microphones=lambda:[(6,"Realtek")]
        with self.assertRaises(ValueError):
            self.session.listen(self.progress.append)
        self.assertEqual(self.speech.records,0)
    def test_spoken_reply_uses_selected_language(self):
        self.session.configure("auto",True,None)
        self.session.listen(self.progress.append)
        reply=self.session.confirm("Hola",self.progress.append)
        with patch("mia_desktop_session.speak_local",return_value=True) as speak:
            self.assertTrue(self.session.say(reply))
            speak.assert_called_once_with(reply["text"],"es")

class BatterySpeechSessionTests(unittest.TestCase):
    def test_battery_opt_in_and_resource_drop_discard_draft(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        session=SimpleNamespace(preferences=lambda:{"spoken":True,"voice":"Dora","regional_voice":True},
            mind=SimpleNamespace(language="en"),voice_renderer=Mock(),
            host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"},
            model=SimpleNamespace(runner_options={"num_thread":4,"num_gpu":16}))
        session.voice_renderer.is_warm.return_value=True
        status={"external_power":False,"available_ram_bytes":7*1024**3,"battery_percent":80}
        report={"runtime_verified_owned":True,"resident_models_count":1,"backend":"vulkan",
                "radeon_vulkan_discovered":True,"runner_threads":4,
                "allocation":{"placement":"hybrid","gpu_bytes":1000}}
        report["admission_identity"]=("process","runner",1,"model","digest")
        evidence=Mock(return_value=report)
        with patch("mia_desktop_session.device_status",return_value=status):
            self.assertEqual(DesktopSession.streaming_voice(session,"Hello"),(None,None))
        with patch("mia_desktop_session.device_status",side_effect=[status,dict(status,available_ram_bytes=1)]),patch("mia_desktop_session.prepare_neural") as prepare:
            chunk,language=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
            self.assertEqual(language,"en")
            self.assertIsNone(chunk("Draft","en",lambda:False))
            prepare.assert_not_called()
        with patch("mia_desktop_session.device_status",return_value=status),patch("mia_desktop_session.prepare_neural",return_value="draft") as prepare:
            chunk,_=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
            self.assertEqual(chunk("Draft","en",lambda:False),"draft")
            self.assertTrue(prepare.call_args.kwargs["warm_only"])
            self.assertIsNone(chunk("Draft","en",lambda:True))
            prepare.assert_called_once()

    def test_ac_disconnect_and_battery_pressure_cancel_active_preparation(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        session=SimpleNamespace(preferences=lambda:{"spoken":True,"voice":"Dora","regional_voice":True},
            mind=SimpleNamespace(language="en"),voice_renderer=Mock(),
            host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"},
            model=SimpleNamespace(runner_options={"num_thread":4,"num_gpu":16}))
        session.voice_renderer.is_warm.return_value=True
        ac={"external_power":True,"available_ram_bytes":7*1024**3,"battery_percent":80}
        battery=dict(ac,external_power=False)
        report={"runtime_verified_owned":True,"resident_models_count":1,"backend":"vulkan",
                "radeon_vulkan_discovered":True,"runner_threads":4,
                "allocation":{"placement":"hybrid","gpu_bytes":1000}}
        report["admission_identity"]=("process","runner",1,"model","digest")
        for initial,drop,evidence in ((ac,battery,None),(battery,dict(battery,available_ram_bytes=1),lambda:report)):
            with self.subTest(initial=initial):
                def render(*args,**kwargs):
                    self.assertTrue(kwargs["cancelled"]())
                    return "discarded draft"
                readings=[initial,initial]+([initial] if evidence else [])+[drop]
                with patch("mia_desktop_session.device_status",side_effect=readings),patch("mia_desktop_session.perf_counter",side_effect=[0,1]),patch("mia_desktop_session.prepare_neural",side_effect=render) as prepare:
                    chunk,_=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
                    self.assertIsNotNone(chunk)
                    self.assertIsNone(chunk("Draft","en",lambda:False))
                    prepare.assert_called_once()

class CorrectiveSpeechTests(unittest.TestCase):
    def fixture(self):
        from types import SimpleNamespace
        from unittest.mock import Mock
        session=SimpleNamespace(preferences=lambda:{"spoken":True,"voice":"Dora","regional_voice":True},
            mind=SimpleNamespace(language="en"),voice_renderer=Mock(),
            host={"device":"ASUS ROG Xbox Ally (2025, Z2 A)"},
            model=SimpleNamespace(runner_options={"num_thread":4,"num_gpu":16}))
        session.voice_renderer.is_warm.return_value=True
        status={"external_power":False,"available_ram_bytes":7*1024**3,"battery_percent":80}
        report={"runtime_verified_owned":True,"resident_models_count":1,"backend":"vulkan",
                "radeon_vulkan_discovered":True,"runner_threads":4,
                "admission_identity":("process","runner",1,"model","digest"),
                "allocation":{"placement":"hybrid","gpu_bytes":1000}}
        return session,status,report

    def test_prefix_tail_revalidate_identity_backend_threads_and_latch(self):
        from unittest.mock import Mock
        session,status,report=self.fixture()
        for invalid in ({},dict(report,backend="cpu"),dict(report,runner_threads=8),
                        dict(report,runtime_verified_owned=False),dict(report,resident_models_count=2),
                        dict(report,admission_identity=("process","runner",2,"model","digest"))):
            with self.subTest(invalid=invalid):
                evidence=Mock(side_effect=[report,report,invalid,report])
                with patch("mia_desktop_session.device_status",return_value=status),patch("mia_desktop_session.prepare_neural",return_value="draft") as prepare:
                    chunk,_=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
                    evidence.assert_not_called()
                    self.assertEqual(chunk("Prefix","en",lambda:False),"draft")
                    self.assertIsNone(chunk("Tail","en",lambda:False))
                    self.assertIsNone(chunk("Tail again","en",lambda:False))
                    prepare.assert_called_once()
                    self.assertEqual(evidence.call_count,3)

    def test_final_check_does_not_reuse_sub_half_second_sample(self):
        from unittest.mock import Mock
        session,status,report=self.fixture()
        for late in (dict(status,available_ram_bytes=1),dict(status,battery_percent=20),{"external_power":None}):
            readings=[status,status,status,late]
            evidence=Mock(return_value=report)
            with patch("mia_desktop_session.device_status",side_effect=readings),patch("mia_desktop_session.perf_counter",return_value=0),patch("mia_desktop_session.prepare_neural",return_value="draft") as prepare:
                chunk,_=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
                self.assertIsNone(chunk("Prefix","en",lambda:False))
                self.assertIsNone(chunk("Tail","en",lambda:False))
                prepare.assert_called_once()

    def test_final_probe_invalidates_draft_and_latches(self):
        from unittest.mock import Mock
        session,status,report=self.fixture()
        evidence=Mock(side_effect=[report,{},report])
        with patch("mia_desktop_session.device_status",return_value=status),patch("mia_desktop_session.prepare_neural",return_value="draft") as prepare:
            chunk,_=DesktopSession.streaming_voice(session,"Hello",battery_evidence=evidence)
            self.assertIsNone(chunk("Prefix","en",lambda:False))
            self.assertIsNone(chunk("Tail","en",lambda:False))
            prepare.assert_called_once()
            self.assertEqual(evidence.call_count,2)

    def test_stream_can_continue_while_evidence_is_waiting(self):
        from threading import Event, current_thread
        from mia_stream_speech import SpeechPreparation
        from unittest.mock import Mock
        session,status,report=self.fixture()
        entered,release=Event(),Event()
        caller=current_thread()
        def evidence():
            self.assertIsNot(current_thread(),caller)
            entered.set()
            release.wait(3)
            return report
        probe=Mock(side_effect=evidence)
        with patch("mia_desktop_session.device_status",return_value=status),patch("mia_desktop_session.prepare_neural",return_value="draft") as prepare:
            chunk,language=DesktopSession.streaming_voice(session,"Hello",battery_evidence=probe)
            probe.assert_not_called()
            speech=SpeechPreparation("Prefix",language,chunk,Event())
            try:
                self.assertTrue(entered.wait(1))
                # This stands in for the next streamed token on the caller.
                self.assertIsNone(speech.audio)
                prepare.assert_not_called()
            finally:
                release.set()
                self.assertEqual(speech.finish(),"draft")
            self.assertEqual(probe.call_count,2)
