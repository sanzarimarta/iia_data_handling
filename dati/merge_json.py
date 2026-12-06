"""Unisce le misurazioni per sensore e le ordina dalla più recente."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

CARTELLA = Path(__file__).resolve().parent
CARTELLA_OUTPUT_JSON = CARTELLA / "json"
CARTELLA_OUTPUT_MERGED = CARTELLA / "merged"


def unisci_misurazioni(suffisso):
    per_sensore = {}
    for percorso in sorted(CARTELLA_OUTPUT_JSON.glob(f"*_{suffisso}.json")):
        if not percorso.is_file():
            continue
        try:
            with percorso.open(encoding="utf-8") as file:
                contenuto = json.load(file)
            codice = contenuto["codice"]
            dati = contenuto["data"]
            if type(codice) is not int:
                raise ValueError("codice del sensore non numerico")
            if not isinstance(dati, list) or any(
                not isinstance(punto, dict) or not isinstance(punto.get("timestamp"), str)
                for punto in dati
            ):
                raise ValueError("serie di misurazioni o timestamp non valido")
        except (OSError, KeyError, TypeError, ValueError) as errore:
            raise ValueError(f"{percorso.name}: {errore}") from errore

        serie = per_sensore.setdefault(
            codice, {"codice": codice, "is_mobile": True, "data": []}
        )
        serie["data"].extend(dati)

    risultato = [per_sensore[codice] for codice in sorted(per_sensore)]
    for serie in risultato:
        serie["data"].sort(key=lambda punto: punto["timestamp"], reverse=True)
    return risultato


def main():
    if not CARTELLA_OUTPUT_JSON.is_dir():
        raise SystemExit(f"Cartella dei JSON di sessione non trovata: {CARTELLA_OUTPUT_JSON}")

    # Legge entrambe le risoluzioni prima di sostituire i file precedenti.
    try:
        risultati = {
            "measurements_merged_1sec.json": unisci_misurazioni("1sec"),
            "measurements_merged.json": unisci_misurazioni("2min"),
        }
    except ValueError as errore:
        raise SystemExit(str(errore)) from errore

    CARTELLA_OUTPUT_MERGED.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=CARTELLA_OUTPUT_MERGED) as temporanea:
        for nome, dati in risultati.items():
            with (Path(temporanea) / nome).open("w", encoding="utf-8") as file:
                json.dump(dati, file, indent=2, ensure_ascii=False, allow_nan=False)
        for nome, dati in risultati.items():
            (Path(temporanea) / nome).replace(CARTELLA_OUTPUT_MERGED / nome)
            print(f"Creato {nome} con {len(dati)} sensori.")


if __name__ == "__main__":
    main()
