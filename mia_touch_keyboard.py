"""Small local touchscreen editor for the MIA composer, independent of Windows OSK."""
import tkinter as tk
from tkinter import ttk

class TouchKeyboard:
    def __init__(self,root,entry,can_edit,send):
        self.root=root
        self.entry=entry
        self.can_edit=can_edit
        self.send=send
        self.window=None
        self.shift=False
        self.letters=[]

    def show(self):
        if not self.can_edit():
            return
        if self.window is not None:
            self.window.lift()
            return
        win=self.window=tk.Toplevel(self.root)
        win.withdraw()
        win.title("Project Mia keyboard")
        win.transient(self.root)
        win.resizable(False,False)
        win.protocol("WM_DELETE_WINDOW",self.hide)
        style=ttk.Style(win)
        style.configure("TouchKey.TButton",font=("Segoe UI",12),padding=(2,6))
        panel=ttk.Frame(win,padding=6)
        panel.pack(fill="both",expand=True)
        self.shift=False
        self.letters=[]
        for row,chars in enumerate(("1234567890","qwertyuiop","asdfghjklñ","zxcvbnm,.?","áéíóúü¿¡'/-")):
            line=ttk.Frame(panel)
            line.pack(fill="x",pady=1)
            for char in chars:
                key=ttk.Button(line,text=char,width=3,style="TouchKey.TButton",
                               command=lambda c=char:self.put(c))
                key.pack(side="left",expand=True,fill="x",padx=1)
                if char.isalpha():
                    self.letters.append((key,char))
        line=ttk.Frame(panel)
        line.pack(fill="x",pady=(3,0))
        for label,action,wide in (("Shift",self.toggle_shift,False),("Space",lambda:self.put(" "),True),
                                  ("Backspace",self.backspace,False),("Hide",self.hide,False),
                                  ("Send",self.send,False)):
            ttk.Button(line,text=label,style="TouchKey.TButton",command=action).pack(
                side="left",fill="x",expand=wide,padx=1)
        win.update_idletasks()
        # Place above the composer when possible; clamp to the actual screen.
        x=max(0,min(self.entry.winfo_rootx(),win.winfo_screenwidth()-win.winfo_reqwidth()))
        y=max(0,min(self.entry.winfo_rooty()-win.winfo_reqheight()-8,
                    win.winfo_screenheight()-win.winfo_reqheight()))
        win.geometry(f"+{x}+{y}")
        win.deiconify()
        win.lift()

    def hide(self):
        if self.window is not None:
            win,self.window=self.window,None
            win.destroy()
        self.letters=[]

    def toggle(self):
        if self.window is None:
            self.show()
        else:
            self.hide()

    def toggle_shift(self):
        self.shift=not self.shift
        for button,char in self.letters:
            button.configure(text=char.upper() if self.shift else char)

    def put(self,char):
        if not self.can_edit():
            return
        if self.entry.selection_present():
            self.entry.delete("sel.first","sel.last")
        self.entry.insert("insert",char.upper() if self.shift else char)
        if self.shift:
            self.toggle_shift()

    def backspace(self):
        if not self.can_edit():
            return
        if self.entry.selection_present():
            self.entry.delete("sel.first","sel.last")
        else:
            i=self.entry.index("insert")
            if i:
                self.entry.delete(i-1,i)
