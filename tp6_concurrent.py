# -*- coding: utf-8 -*-
import sys
import time
import re
import unicodedata
from ivy.std_api import IvyInit, IvyStart, IvyStop, IvySendMsg
from bs4 import BeautifulSoup, NavigableString

# ---------------------------------------------------------------------
# CONFIGURATION
# ---------------------------------------------------------------------

IVY_AGENT_NAME = "MoteurMultimodal_Concurrent"
HTML_FILE = "Toulouse.html"

TAG_MAP_BLOCK = {
    'h1': 'Titre 1',
    'h2': 'Titre 2',
    'h3': 'Titre 3',
    'p':  'Paragraphe',
    'li': 'Liste',
}
TAG_MAP_INLINE = {
    'b':  'Gras',
    'i':  'Italique',
    'strong': 'Important',
    'em': 'Emphase',
    'u': 'Souligné',
}

VITESSE_LECTURE = 0.1
PAUSE_ATTRIBUT = 1.0

# ---------------------------------------------------------------------
# GESTIONNAIRES IVY (inchangés)
# ---------------------------------------------------------------------

def on_connect(agent, event):
    print(f"[{IVY_AGENT_NAME}] Connecté au bus Ivy.")
    
def on_disconnect(agent, event):
    print(f"[{IVY_AGENT_NAME}] Déconnecté du bus Ivy.")
    sys.exit(0)

# ---------------------------------------------------------------------
# FONCTIONS DE NETTOYAGE ET D'ENVOI
# ---------------------------------------------------------------------

def sanitize_text(text):
    """Nettoie le texte des caractères non-lisibles par le TTS."""
    
    text = text.replace('\u00A0', ' ')

    text = unicodedata.normalize('NFKD', text)
    text = ''.join(ch for ch in text if not unicodedata.combining(ch))

    text = re.sub(r'/[^/]*?/', '', text)

    text = re.sub(r'[ˈɔ]', '', text)

    text = re.sub(r'^\)\s*', '', text)
    
    text = re.sub(r'[\n\t\r]+', ' ', text)

    text = ''.join(ch if 32 <= ord(ch) < 127 else ' ' for ch in text)

    text = re.sub(r' +', ' ', text) 
    
    text = text.strip()
    return text

def send_to_tts(text):
    cleaned_text = sanitize_text(text)
    if not cleaned_text:
        return

    safe_text = cleaned_text.replace('"', "'")

    print(f"  [PAROLE]   {safe_text}")
    IvySendMsg(f'ppilot5 Say="{safe_text}"')

    duree_lecture = 0.5 + (len(cleaned_text) * VITESSE_LECTURE)
    time.sleep(duree_lecture)

def send_to_braille(text):
    """Envoie du texte au Braille (tronqué)."""
    text_tronque = text[:10]
    print(f"  [BRAILLE]  {text_tronque}")
    IvySendMsg(f"Braille_display Text={text_tronque}")

# ---------------------------------------------------------------------
# FONCTION DE LECTURE RÉCURSIVE
# ---------------------------------------------------------------------

def process_node_recursively(node):
    """Parcourt récursivement le document et envoie les infos à Ivy."""
    
    if isinstance(node, NavigableString):
        cleaned_text = node.strip()
        if cleaned_text:
            print(f"\n--- Contenu (Texte) ---")
            IvySendMsg("Braille_display Text=") 
            send_to_tts(cleaned_text)

    elif node.name:
        
        attribute_text = TAG_MAP_BLOCK.get(node.name) or TAG_MAP_INLINE.get(node.name)

        if attribute_text:
            print(f"\n--- Attribut ({node.name}) ---")
            send_to_braille(attribute_text)
            send_to_tts(attribute_text)
            time.sleep(PAUSE_ATTRIBUT)
            
            if node.name in TAG_MAP_BLOCK:
                IvySendMsg("Braille_display Text=")
            
            for child in node.contents:
                process_node_recursively(child)
            
            if node.name in TAG_MAP_INLINE:
                IvySendMsg("Braille_display Text=")

        elif hasattr(node, 'contents'):
            for child in node.contents:
                process_node_recursively(child)

# ---------------------------------------------------------------------
# FONCTION PRINCIPALE
# ---------------------------------------------------------------------

def lire_document():
    """Charge le HTML et lance le parsing récursif."""
    print(f"[{IVY_AGENT_NAME}] Démarrage de la lecture de {HTML_FILE}...")
    
    try:
        #
        with open(HTML_FILE, 'r', encoding='utf-8') as f:
            soup = BeautifulSoup(f, 'html.parser')
            
    except FileNotFoundError:
        print(f"ERREUR: Le fichier {HTML_FILE} est introuvable.", file=sys.stderr)
        return
    except UnicodeDecodeError:
        print(f"ERREUR D'ENCODAGE: Le fichier {HTML_FILE} n'est pas en UTF-8.", file=sys.stderr)
        print("Essayez de le ré-enregistrer en UTF-8 ou de changer l'encodeur dans le script (ex: 'latin-1').")
        return
    except Exception as e:
        print(f"ERREUR lors de la lecture du fichier: {e}", file=sys.stderr)
        return

    if not soup.body:
        print("ERREUR: Le fichier HTML ne contient pas de balise <body>.", file=sys.stderr)
        return

    process_node_recursively(soup.body)

    print("\nFin de la lecture.")
    send_to_tts("Fin du document")
    send_to_braille("Fin")
    time.sleep(2)

# ---------------------------------------------------------------------
# PROGRAMME PRINCIPAL (inchangé)
# ---------------------------------------------------------------------

if __name__ == "__main__":
    IvyInit(
        IVY_AGENT_NAME,
        f"[{IVY_AGENT_NAME}] Prêt.",
        0,
        on_connect,
        on_disconnect
    )
    
    IvyStart()
    print(f"[{IVY_AGENT_NAME}] En attente de connexion au bus...")
    time.sleep(1.0) 
    
    lire_document()

    print(f"[{IVY_AGENT_NAME}] Arrêt.")
    IvyStop()
