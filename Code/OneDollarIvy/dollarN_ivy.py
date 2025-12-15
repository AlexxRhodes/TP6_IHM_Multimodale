from ivy.std_api import IvyInit, IvyStart, IvyStop, IvyBindMsg, IvySendMsg
import datetime, json, os
from dollarN import NRecognizer

TEMPLATE_FILE = "templates.json"

# Initialisation du recognizer
recognizer = NRecognizer()

# Charger les templates sauvegardés
if os.path.exists(TEMPLATE_FILE):
    with open(TEMPLATE_FILE, "r") as f:
        templates = json.load(f)
        for name, strokes in templates.items():
            recognizer.add_template(name, strokes)
    print(f"[Recognizer] Loaded {len(templates)} templates from {TEMPLATE_FILE}")
else:
    # Ajout de quelques templates par défaut
    recognizer.add_template("triangle", [[(30,7),(103,7),(67,87),(30,7)]])
    recognizer.add_template("V", [
        [(0,0),(50,100)],
        [(100,0),(50,100)]
    ])
    print("[Recognizer] No template file found, using defaults.")

# Sauvegarder un template dans le fichier JSON
def save_template(name, strokes):
    if os.path.exists(TEMPLATE_FILE):
        with open(TEMPLATE_FILE, "r") as f:
            templates = json.load(f)
    else:
        templates = {}
    templates[name] = strokes
    with open(TEMPLATE_FILE, "w") as f:
        json.dump(templates, f, indent=2)
    print(f"[Recognizer] Template '{name}' saved.")

# Callbacks Ivy
def on_die(agent, id):
    print(f"[Ivy] {agent} disconnected")

# Reconnaissance et envoi
def recognize_and_send(strokes):
    name, score = recognizer.recognize(strokes)
    ts = datetime.datetime.now().isoformat()

    if name and score > 0.7:
        IvySendMsg(f"GESTURE_RECOGNIZED name={name} score={score:.2f} ts={ts} strokes={len(strokes)}")
    else:
        IvySendMsg(f"GESTURE_REJECTED ts={ts}")

# Parser strokes depuis une chaîne
def parse_strokes(raw: str):
    strokes = []
    for stroke_str in raw.split("|"):
        stroke = []
        for pair in stroke_str.split(";"):
            if pair.strip() == "":
                continue
            x,y = pair.split(",")
            stroke.append((float(x), float(y)))
        if stroke:
            strokes.append(stroke)
    return strokes

# Callback pour DRAW_GESTURE
def on_draw(agent, msg):
    strokes = parse_strokes(msg)
    recognize_and_send(strokes)

# Callback pour ADD_TEMPLATE
def on_add_template(agent, msg):
    try:
        parts = msg.split(" ", 1)
        name = parts[0]
        stroke_str = parts[1]
        strokes = parse_strokes(stroke_str)
        recognizer.add_template(name, strokes)
        save_template(name, strokes)
        IvySendMsg(f"GESTURE_TEMPLATE_ADDED name={name} strokes={len(strokes)}")
    except Exception as e:
        IvySendMsg(f"GESTURE_TEMPLATE_ERROR error={str(e)}")

# Initialisation Ivy
IvyInit("Recognizer", "READY", None, on_die)
IvyBindMsg(on_draw, "^DRAW_GESTURE (.*)")
IvyBindMsg(on_add_template, "^ADD_TEMPLATE (.*)")
IvyStart("127.0.0.1:2010")

print("Recognizer running... Send DRAW_GESTURE or ADD_TEMPLATE messages.")

# Boucle infinie
import time
try:
    while True:
        time.sleep(1)
except KeyboardInterrupt:
    IvyStop()
