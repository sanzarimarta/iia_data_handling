"""Scarica gli allegati email, elabora le coppie CSV-GPX e aggiorna i merge."""

import argparse
import subprocess
import sys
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


def elabora_dati_locali():
    """Elabora i CSV e GPX già presenti in dati/ e aggiorna i merge JSON."""
    stato = esegui(
        DATI / "correggi_csv_gpx.py",
        "Elaborazione delle coppie CSV-GPX presenti in dati/",
    )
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


def main():
    parser = argparse.ArgumentParser(
        description="Aggiorna i dati usando le email oppure i file già presenti in dati/."
    )
    parser.add_argument(
        "--email",
        choices=("si", "no"),
        required=True,
        help="indica se leggere la Posta in arrivo prima di elaborare i dati (si/no)",
    )
    parser.add_argument(
        "--richiedi-accesso",
        action="store_true",
        help="forza una nuova autenticazione Microsoft (usabile con --email si)",
    )
    args = parser.parse_args()

    if args.richiedi_accesso and args.email == "no":
        parser.error("--richiedi-accesso si può usare solo insieme a --email si")

    if args.email == "si":
        comando_outlook = [sys.executable, str(PROGETTO / "leggi_email_outlook_desktop.py")]
        if args.richiedi_accesso:
            comando_outlook.append("--richiedi-accesso")
        print("\nLettura della Posta in arrivo", flush=True)
        risultato = subprocess.run(comando_outlook, cwd=PROGETTO)
        if risultato.returncode:
            return risultato.returncode
    else:
        print("\nLettura email saltata: userò i file CSV e GPX già presenti in dati/.")

    return elabora_dati_locali()


if __name__ == "__main__":
    raise SystemExit(main())
