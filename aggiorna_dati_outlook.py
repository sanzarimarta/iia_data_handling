"""Scarica gli allegati Outlook, elabora le nuove coppie e aggiorna i merge.

Avvio: python aggiorna_dati_outlook.py
Richiede Windows, Outlook classico e pywin32 per la lettura delle email.
"""

import subprocess
import sys
import argparse
from pathlib import Path

PROGETTO = Path(__file__).resolve().parent
DATI = PROGETTO / "dati"


def esegui(script, descrizione):
    print(f"\n{descrizione}", flush=True)
    risultato = subprocess.run([sys.executable, str(script)], cwd=PROGETTO)
    if risultato.returncode:
        print(
            f"{descrizione} interrotta (codice {risultato.returncode}).",
            file=sys.stderr,
        )
    return risultato.returncode


def main():
    parser = argparse.ArgumentParser(description="Scarica e aggiorna i dati ricevuti via Outlook.")
    parser.add_argument(
        "--richiedi-accesso",
        action="store_true",
        help="mostra la finestra MAPI per selezionare/confermare il profilo Outlook",
    )
    args = parser.parse_args()

    comando_outlook = [sys.executable, str(PROGETTO / "leggi_email_outlook_desktop.py")]
    if args.richiedi_accesso:
        comando_outlook.append("--richiedi-accesso")
    print("\nLettura di Outlook", flush=True)
    risultato = subprocess.run(comando_outlook, cwd=PROGETTO)
    stato = risultato.returncode
    if stato:
        return stato

    stato = esegui(DATI / "correggi_csv_gpx.py", "Elaborazione delle nuove coppie CSV-GPX")
    if stato:
        return stato

    cartella_json = DATI / "json"
    if not any(
        percorso.is_file()
        for suffisso in ("1sec", "2min")
        for percorso in cartella_json.glob(f"*_{suffisso}.json")
    ):
        print("\nNessun JSON di sessione da unire.")
        return 0

    return esegui(DATI / "merge_json.py", "Aggiornamento del merge JSON")


if __name__ == "__main__":
    raise SystemExit(main())
