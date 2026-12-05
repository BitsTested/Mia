"""Standalone, windowed updater. Launched only after the app has closed."""
import queue
import sys
import threading
import tkinter as tk
from tkinter import ttk, messagebox
from pathlib import Path
import subprocess
from mia_release import Release, install_release
from mia_maintenance import rollback_update

def main():
    restore = sys.argv[1:] == ["rollback"]
    root=tk.Tk()
    root.title("Project Mia — Restore previous version" if restore else "Project Mia — Software update")
    root.geometry("470x220")
    root.resizable(False,False)
    root.protocol("WM_DELETE_WINDOW",lambda:None)
    directory=Path(__file__).resolve().parent
    events=queue.Queue()
    panel=ttk.Frame(root,padding=20)
    panel.pack(fill="both",expand=True)
    message=tk.StringVar(value="Preparing update...")
    ttk.Label(panel,text="Restoring MIA" if restore else "Updating MIA",font=("Segoe UI",17,"bold")).pack(anchor="w")
    ttk.Label(panel,textvariable=message,wraplength=420).pack(fill="x",pady=12)
    bar=ttk.Progressbar(panel,mode="indeterminate")
    bar.pack(fill="x")
    bar.start(12)
    def work():
        try:
            if restore:
                events.put(("progress","Restoring the previous application files."))
                changed=rollback_update(directory)
            else:
                release=Release(*sys.argv[1:])
                events.put(("progress","Downloading and verifying the release, then backing up memories and replacing source files."))
                changed=install_release(directory,release)
            events.put(("done",changed))
        except Exception as exc:
            detail = f"{type(exc).__name__}: {exc}"
            try:
                logfile = Path.home() / ".mia" / "update-last-error.txt"
                logfile.parent.mkdir(parents=True, exist_ok=True)
                logfile.write_text(detail, encoding="utf-8")
            except OSError:
                pass
            events.put(("error",detail[:1000]))
    def poll():
        try:
            kind,value=events.get_nowait()
        except queue.Empty:
            root.after(80,poll)
            return
        if kind=="progress":
            message.set(value)
            root.after(80,poll)
            return
        bar.stop()
        if kind=="done":
            try:
                subprocess.Popen([sys.executable,str(directory/"mia_desktop.pyw")],cwd=str(directory))
            except OSError as exc:
                messagebox.showerror("MIA","Could not reopen MIA. Open it from your desktop shortcut.\n"+str(exc),parent=root)
            root.destroy()
        else:
            message.set("Application file operation did not complete.")
            messagebox.showerror("MIA update",value+"\nOpen your existing MIA shortcut after checking recovery if necessary.",parent=root)
            def reopen():
                try:
                    subprocess.Popen([sys.executable,str(directory/"mia_desktop.pyw")],cwd=str(directory))
                except OSError as exc:
                    messagebox.showerror("MIA",str(exc),parent=root)
                    return
                root.destroy()
            ttk.Button(panel,text="Reopen MIA",command=reopen).pack(pady=(10,0))
            ttk.Button(panel,text="Close",command=root.destroy).pack()
            root.protocol("WM_DELETE_WINDOW",root.destroy)
    threading.Thread(target=work,daemon=False).start()
    root.after(80,poll)
    root.mainloop()

if __name__=="__main__":
    main()
