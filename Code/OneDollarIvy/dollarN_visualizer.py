import tkinter as tk
from tkinter import simpledialog, messagebox
from ivy.std_api import IvyInit, IvyStart, IvyStop, IvySendMsg
import datetime, json, os
from dollarN import NRecognizer

TEMPLATE_FILE = "templates.json"

# --- Initialisation recognizer ---
recognizer = NRecognizer()

# Charger les templates sauvegardés
if os.path.exists(TEMPLATE_FILE):
    with open(TEMPLATE_FILE, "r") as f:
        templates = json.load(f)
        for name, strokes in templates.items():
            recognizer.add_template(name, strokes)
    print(f"[Recognizer] Loaded {len(templates)} templates from {TEMPLATE_FILE}")
else:
    # Templates par défaut
    recognizer.add_template("triangle", [[(30,7),(103,7),(67,87),(30,7)]])
    recognizer.add_template("V", [
        [(0,0),(50,100)],
        [(100,0),(50,100)]
    ])
    print("[Recognizer] No template file found, using defaults.")

def save_template(name, strokes):
    """Sauvegarde dans templates.json"""
    if os.path.exists(TEMPLATE_FILE):
        with open(TEMPLATE_FILE, "r") as f:
            templates = json.load(f)
    else:
        templates = {}
    templates[name] = strokes
    with open(TEMPLATE_FILE, "w") as f:
        json.dump(templates, f, indent=2)
    print(f"[Recognizer] Template '{name}' saved.")

# --- Fonctions Ivy ---
def send_ivy_result(name, score, strokes):
    ts = datetime.datetime.now().isoformat()
    if name and score > 0.7:
        IvySendMsg(f"GESTURE_RECOGNIZED name={name} score={score:.2f} ts={ts} strokes={len(strokes)}")
    else:
        IvySendMsg(f"GESTURE_REJECTED ts={ts}")

def send_ivy_template_added(name, strokes):
    IvySendMsg(f"GESTURE_TEMPLATE_ADDED name={name} strokes={len(strokes)}")

IvyInit("Recognizer", "READY", None, None)
IvyStart("127.0.0.1:2010")

# --- Interface Tkinter ---
class GestureCanvas(tk.Canvas):
    def __init__(self, master, **kwargs):
        super().__init__(master, bg="white", **kwargs)
        self.strokes = []     # liste de strokes
        self.current = []     # stroke en cours
        self.bind("<ButtonPress-1>", self.start_stroke)
        self.bind("<B1-Motion>", self.draw_stroke)
        self.bind("<ButtonRelease-1>", self.end_stroke)

    def start_stroke(self, event):
        self.current = [(event.x, event.y)]
        self.create_oval(event.x-2, event.y-2, event.x+2, event.y+2, fill="black")

    def draw_stroke(self, event):
        x,y = event.x, event.y
        lastx, lasty = self.current[-1]
        self.create_line(lastx, lasty, x, y, fill="black")
        self.current.append((x,y))

    def end_stroke(self, event):
        self.strokes.append(self.current)
        self.current = []

    def clear(self):
        self.delete("all")
        self.strokes = []

# --- Application principale ---
class RecognizerApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Gesture Recognizer Widget")
        self.geometry("400x450")

        self.canvas = GestureCanvas(self, width=300, height=300)
        self.canvas.pack(pady=10)

        self.label = tk.Label(self, text="Tracez un geste, puis cliquez sur un bouton")
        self.label.pack()

        btn_frame = tk.Frame(self)
        btn_frame.pack()

        tk.Button(btn_frame, text="Reconnaître", command=self.recognize).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Ajouter template", command=self.add_template).pack(side="left", padx=5)
        tk.Button(btn_frame, text="Effacer", command=self.canvas.clear).pack(side="left", padx=5)

    def recognize(self):
        strokes = self.canvas.strokes
        if not strokes:
            self.label.config(text="Aucun geste dessiné")
            return

        name, score = recognizer.recognize(strokes)
        send_ivy_result(name, score, strokes)

        if name and score > 0.7:
            self.label.config(text=f"Geste reconnu: {name} ({score:.2f})")
        else:
            self.label.config(text="Geste non reconnu")

        self.canvas.clear()

    def add_template(self):
        strokes = self.canvas.strokes
        if not strokes:
            messagebox.showwarning("Attention", "Dessinez un geste avant d'ajouter un template.")
            return

        name = simpledialog.askstring("Nouveau template", "Nom du geste :")
        if not name:
            return

        recognizer.add_template(name, strokes)
        save_template(name, strokes)
        send_ivy_template_added(name, strokes)

        self.label.config(text=f"Template '{name}' ajouté avec {len(strokes)} stroke(s).")
        self.canvas.clear()

# --- Lancer l'app ---
if __name__ == "__main__":
    app = RecognizerApp()
    app.mainloop()
    IvyStop()
