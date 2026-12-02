"""Native MIA desktop window. Tk UI stays responsive during local inference."""
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from tkinter.scrolledtext import ScrolledText
from mia_desktop_session import DesktopSession

BG="#10141e"
PANEL="#1a2130"
TEXT="#e6edf7"
MUTED="#9eafc6"
ACCENT="#a88cf7"

class Worker:
    def __init__(self, factory=DesktopSession):
        self.jobs=queue.Queue()
        self.events=queue.Queue()
        self.thread=threading.Thread(target=self.loop,args=(factory,),daemon=False)
        self.thread.start()

    def loop(self,factory):
        session=None
        try:
            session=factory()
            self.events.put(("ready",session.preferences()))
            while True:
                job,args=self.jobs.get()
                if job=="close":
                    break
                try:
                    progress=lambda text:self.events.put(("status",text))
                    if job=="listen":
                        self.events.put(("review",session.listen(progress)))
                    elif job in ("respond","confirm"):
                        result=getattr(session,job)(*args,progress)
                        self.events.put(("reply",result))
                        if result["speak"]:
                            progress("MIA is speaking...")
                            if not session.say(result):
                                self.events.put(("notice","Local voice unavailable; text is still available."))
                        self.events.put(("idle",None))
                    elif job=="microphones":
                        self.events.put(("devices",session.microphones()))
                    elif job=="configure":
                        session.configure(*args)
                        self.events.put(("idle",None))
                    elif job=="discard":
                        session.discard()
                        self.events.put(("idle",None))
                except Exception as exc:
                    self.events.put(("error",str(exc)[:350] or type(exc).__name__))
        except Exception as exc:
            self.events.put(("fatal",str(exc)[:350]))
        finally:
            if session:
                session.close()
            self.events.put(("closed",None))

    def submit(self,job,*args):
        self.jobs.put((job,args))

class App:
    def __init__(self,root):
        self.root=root
        self.worker=Worker()
        self.busy=True
        self.closing=False
        self.pending=False
        self.devices={}
        self.saved_mic=None
        root.title("MIA — Local companion")
        root.geometry("920x650")
        root.minsize(600,460)
        root.configure(bg=BG)
        root.protocol("WM_DELETE_WINDOW",self.close)
        style=ttk.Style()
        style.theme_use("clam")
        style.configure("TFrame",background=BG)
        style.configure("TLabel",background=BG,foreground=TEXT,font=("Segoe UI",11))
        style.configure("TButton",font=("Segoe UI",11),padding=(12,9))
        style.configure("TCheckbutton",background=BG,foreground=TEXT,font=("Segoe UI",11))
        style.configure("TCombobox",padding=5)
        outer=ttk.Frame(root,padding=18)
        outer.pack(fill="both",expand=True)
        header=ttk.Frame(outer)
        header.pack(fill="x")
        ttk.Label(header,text="MIA",font=("Segoe UI",25,"bold"),foreground=ACCENT).pack(side="left")
        ttk.Label(header,text="Local companion",foreground=MUTED).pack(side="left",padx=12)
        self.status=tk.StringVar(value="Opening MIA...")
        ttk.Label(outer,textvariable=self.status,foreground=ACCENT,wraplength=800).pack(fill="x",pady=(5,12))
        self.chat=ScrolledText(outer,wrap="word",bg=PANEL,fg=TEXT,insertbackground=TEXT,
                                relief="flat",padx=14,pady=12,font=("Segoe UI",12),state="disabled")
        self.chat.pack(fill="both",expand=True)
        self.chat.tag_config("speaker",foreground=ACCENT,font=("Segoe UI",11,"bold"))
        self.chat.tag_config("notice",foreground=MUTED)
        self.review=tk.StringVar(value="")
        ttk.Label(outer,textvariable=self.review,foreground=ACCENT,wraplength=820).pack(fill="x",pady=(8,0))
        inputrow=ttk.Frame(outer)
        inputrow.pack(fill="x",pady=6)
        self.entry=ttk.Entry(inputrow,font=("Segoe UI",13))
        self.entry.pack(side="left",fill="x",expand=True,ipady=8)
        self.entry.bind("<Return>",lambda _:self.send())
        self.send_button=ttk.Button(inputrow,text="Send",command=self.send)
        self.send_button.pack(side="left",padx=(8,0))
        self.mic_button=ttk.Button(inputrow,text="Speak",command=self.listen)
        self.mic_button.pack(side="left",padx=(8,0))
        self.cancel_button=ttk.Button(inputrow,text="Discard",command=self.discard)
        self.cancel_button.pack(side="left",padx=(8,0))
        options=ttk.Frame(outer)
        options.pack(fill="x")
        self.language=tk.StringVar(value="auto")
        self.spoken=tk.BooleanVar(value=False)
        self.mic=tk.StringVar(value="System default")
        self.language_box=ttk.Combobox(options,textvariable=self.language,values=("auto","en","es"),state="readonly",width=6)
        self.language_box.pack(side="left",padx=(0,8))
        self.language_box.bind("<<ComboboxSelected>>",lambda _:self.save_settings())
        self.spoken_box=ttk.Checkbutton(options,text="Spoken replies",variable=self.spoken,command=self.save_settings)
        self.spoken_box.pack(side="left",padx=(0,8))
        self.mic_box=ttk.Combobox(options,textvariable=self.mic,values=("System default",),state="readonly",width=25)
        self.mic_box.pack(side="left",fill="x",expand=True)
        self.mic_box.bind("<<ComboboxSelected>>",lambda _:self.select_mic())
        self.refresh_button=ttk.Button(options,text="Mics",command=self.refresh_mics)
        self.refresh_button.pack(side="left",padx=6)
        tools=ttk.Frame(outer)
        tools.pack(fill="x",pady=(6,0))
        self.memory_button=ttk.Button(tools,text="Memory",command=lambda:self.command("/memory"))
        self.memory_button.pack(side="left")
        self.new_button=ttk.Button(tools,text="New chat",command=lambda:self.command("/newchat"))
        self.new_button.pack(side="left",padx=6)
        self.append("MIA","Hello. I'm ready to talk when the local engine is available.")
        self.set_busy(True)
        root.after(80,self.poll)

    def append(self,speaker,text):
        self.chat.configure(state="normal")
        self.chat.insert("end",speaker+"\n","speaker")
        self.chat.insert("end",text+"\n\n")
        self.chat.configure(state="disabled")
        self.chat.see("end")

    def set_busy(self,busy):
        self.busy=busy
        for widget in (self.mic_button,self.refresh_button,self.spoken_box,self.memory_button,self.new_button):
            widget.configure(state="disabled" if busy or self.pending else "normal")
        for widget in (self.language_box,self.mic_box):
            widget.configure(state="disabled" if busy or self.pending else "readonly")
        self.send_button.configure(state="disabled" if busy else "normal")
        self.entry.configure(state="disabled" if busy else "normal")
        self.cancel_button.configure(state="normal" if self.pending and not busy else "disabled")

    def submit(self,job,*args):
        self.set_busy(True)
        self.worker.submit(job,*args)

    def send(self):
        if self.busy or self.closing:
            return
        text=self.entry.get().strip()
        if not text or len(text)>4000:
            return
        if self.pending and text.startswith("/"):
            self.status.set("Edit the spoken sentence, or discard it. Commands must be typed separately.")
            return
        if text.casefold()=="/quit" and not self.pending:
            self.close()
            return
        self.entry.delete(0,"end")
        self.append("You",text)
        self.review.set("")
        job="confirm" if self.pending else "respond"
        self.pending=False
        self.status.set("MIA is thinking...")
        self.submit(job,text)

    def command(self,cmd):
        if not self.busy and not self.pending:
            self.status.set("Reading local state...")
            self.submit("respond",cmd)

    def listen(self):
        if not self.busy and not self.pending:
            self.status.set("Preparing microphone...")
            self.submit("listen")

    def discard(self):
        self.pending=False
        self.entry.delete(0,"end")
        self.review.set("")
        self.submit("discard")

    def save_settings(self):
        if not self.busy:
            self.submit("configure",self.language.get(),self.spoken.get(),self.saved_mic)

    def select_mic(self):
        self.saved_mic=self.devices.get(self.mic.get())
        self.save_settings()

    def refresh_mics(self):
        if not self.busy:
            self.submit("microphones")

    def poll(self):
        try:
            while True:
                kind,value=self.worker.events.get_nowait()
                if kind=="closed":
                    self.root.destroy()
                    return
                if self.closing:
                    continue
                if kind=="ready":
                    self.language.set(value["language"])
                    self.spoken.set(value["spoken"])
                    self.saved_mic=value["microphone"]
                    self.status.set("Ready — local model configured, not yet tested")
                    self.set_busy(False)
                    self.refresh_mics()
                elif kind=="devices":
                    counts={}
                    for _,name in value:
                        counts[name]=counts.get(name,0)+1
                    self.devices={"System default":None}
                    self.devices.update({name:name for _,name in value if counts[name]==1})
                    # Duplicate names cannot be reliably persisted; use default or choose a unique input.
                    if self.saved_mic and self.saved_mic not in self.devices:
                        self.status.set("Saved microphone unavailable. Choose another input.")
                        self.mic.set("System default")
                    else:
                        self.mic.set(self.saved_mic or "System default")
                        self.status.set("Ready — microphone list loaded")
                    self.mic_box.configure(values=list(self.devices))
                    self.set_busy(False)
                elif kind=="status":
                    self.status.set(value)
                elif kind=="reply":
                    self.append("MIA",value["text"])
                elif kind=="review":
                    self.pending=True
                    self.set_busy(False)
                    self.entry.delete(0,"end")
                    self.entry.insert(0,value["suggestion"])
                    details="Review what MIA heard: "+value["original"]
                    if value["uncertain"]:
                        details+=" | Possibly misheard: "+", ".join(value["uncertain"])
                    if value["language_probability"]<0.75:
                        details+=" | Language uncertain"
                    self.review.set(details)
                    self.status.set("Edit or tap Send to confirm; Discard to cancel.")
                    self.entry.focus_set()
                elif kind=="idle":
                    self.set_busy(False)
                    self.status.set("Ready")
                elif kind in ("notice","error","fatal"):
                    self.append("System",value)
                    if kind=="error":
                        self.pending=False
                        self.set_busy(False)
                        self.status.set("Check message above; typed input remains available.")
                    elif kind=="fatal":
                        self.status.set("Could not start MIA.")
                        messagebox.showerror("MIA",value)
        except queue.Empty:
            pass
        self.root.after(80,self.poll)

    def close(self):
        if self.closing:
            return
        if self.busy and not messagebox.askyesno("Close MIA","Finish the current operation and close?"):
            return
        self.closing=True
        self.set_busy(True)
        self.status.set("Finishing current operation before closing...")
        self.worker.submit("close")

def main():
    root=tk.Tk()
    App(root)
    root.mainloop()

if __name__=="__main__":
    main()
