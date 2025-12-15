@echo off
echo ===================================================
echo Lancement du systeme multimodal
echo ===================================================
echo.

echo [1/4] Demarrage de Braille_display...
start "Braille_display" cmd /c "cd Ressources\BRAILLE && Braille_display.exe"

echo [2/4] Demarrage de ppilot5 (synthese vocale)...
start "ppilot5" cmd /c "cd Code\ppilot5 && ppilot5.exe"

echo [3/4] Attente de la connexion au bus Ivy (3 secondes)...
timeout /t 3 /nobreak >nul

echo [4/4] Lancement du script Python...
echo.
python tp6_concurrent.py

echo.
echo ===================================================
echo Fermeture des applications...
echo ===================================================

taskkill /F /IM Braille_display.exe >nul 2>&1

taskkill /F /IM ppilot5.exe >nul 2>&1

echo Toutes les applications ont ete fermees.
echo.
pause
