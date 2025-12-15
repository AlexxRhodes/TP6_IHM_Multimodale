# Multimodalité en sortie

Ce projet implémente un mini‑moteur de fission multimodale pour présenter un document HTML de façon non‑visuelle, en combinant synthèse vocale (ppilot5/SAPI) et affichage sur une plage braille simulée.

## Objectif (résumé du sujet)
- Présenter le contenu textuel d’un document et ses attributs typo‑dimensionnels.
- Étudier l’« équivalence d’effet » (CARE) en sortie : mêmes informations restituées par plusieurs modalités pour des usagers non‑voyants.

## Fonctionnement
- Modalité concurrente : les attributs (titre, gras, italique, souligné, liste) sont annoncés à la voix et affichés sur la plage braille simulée.
- Modalité synergique : le texte est lu pendant que les attributs sont présentés (braille) et/ou annoncés (voix).
- Nettoyage du texte avant TTS : suppression des espaces insécables, des notations phonétiques (/…/), des accents (normalisation), et des caractères non‑ASCII problématiques.

## Lancement
- Utiliser le lanceur pour démarrer tous les agents puis le moteur multimodal.

```powershell
.\launcher.bat
```

- Le lanceur démarre :
  - Braille_display (plage braille simulée)
  - ppilot5 (agent Ivy de synthèse vocale SAPI5)
  - le script Python `tp6.py`

## Limitation connue
- Parfois, certaines phrases ne sont **pas lues** par ppilot5 (durée affichée égale à 0 dans l’interface Ivy), alors même que la commande Ivy "ppilot5 Say=\"...\"" est envoyée.
- Après beaucoup de recherches et de tests, ce comportement n’a pas pu être éliminé de façon fiable avec ppilot5/SAPI : certains fragments courts ou contenant des vestiges de nettoyage semblent être ignorés.
- Contournements partiels testés (ponctuation, regroupement de fragments, nettoyage renforcé) : améliorent parfois la lecture mais ne garantissent pas l’absence de silences.

### Piste de contournement
- Utiliser un **autre outil de TTS** ou un moteur TTS Python alternatif pour remplacer ppilot5, afin d’éviter ce problème.

## Fichiers utiles
- `tp6.py` : moteur multimodal (parsing HTML, envoi Ivy, nettoyage texte).
- `launcher.bat` : démarre Braille_display, ppilot5 puis `tp6.py`.
- `Toulouse.html` : document de test.