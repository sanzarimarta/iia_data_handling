"""Abbina i CSV e GPX per dispositivo e orario e genera le serie di misure.

Legge i CSV da dati/csv/<dispositivo> e i GPX da dati/gpx. Le coppie completate
sono registrate in _processati.json e i loro file restano esclusi dai
passaggi successivi. Usa solo la libreria standard di Python.
"""

import csv
import json
import re
import traceback
import xml.etree.ElementTree as ET
from bisect import bisect_left
from datetime import datetime, timedelta, timezone
from math import isfinite
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

from src import metadati_utils, utils

CARTELLA = Path(__file__).resolve().parent
CARTELLA_OUTPUT = CARTELLA / "corretti"
CARTELLA_OUTPUT_JSON = CARTELLA / "json"
CARTELLA_OUTPUT_MERGED = CARTELLA / "merged"
FILE_REGISTRO = CARTELLA / "_processati.json"

DELTA_MAX_MINUTI = 30
TOLLERANZA_MATCH_SECONDI = 30
MISURAZIONI = ("CO2", "TCO2", "RHCO2", "PM1", "PM10", "VOCi", "NOXi")
MESI_IT = {
    "gen": 1, "feb": 2, "mar": 3, "apr": 4, "mag": 5, "giu": 6,
    "lug": 7, "ago": 8, "set": 9, "ott": 10, "nov": 11, "dic": 12,
}
RE_CSV_FILENAME = re.compile(
    r"(\d{4})-(\d{1,2})-(\d{1,2})-(\d{1,2})-(\d{1,2})-(\d{1,2})_(E[1-9][0-9]*)\.csv",
    re.IGNORECASE,
)
RE_GPX_FILENAME = re.compile(
    r"(\d{1,2})_([a-z]{3})_(\d{4})_+(\d{1,2})_(\d{1,2})_(\d{1,2})_(E[1-9][0-9]*)\.gpx",
    re.IGNORECASE,
)
NS = {
    "gpx": "http://www.topografix.com/GPX/1/1",
    "geotracker": "http://ilyabogdanovich.com/gpx/extensions/geotracker",
}
ET.register_namespace("", NS["gpx"])
ET.register_namespace("geotracker", NS["geotracker"])


def parse_csv_filename(nome_file):
    match = RE_CSV_FILENAME.fullmatch(Path(nome_file).name)
    if match is None:
        return None
    *campi, dispositivo = match.groups()
    try:
        return datetime(*map(int, campi)), dispositivo.upper()
    except ValueError:
        return None


def parse_gpx_filename(nome_file):
    match = RE_GPX_FILENAME.fullmatch(Path(nome_file).name)
    if match is None:
        return None
    giorno, mese, anno, ore, minuti, secondi, dispositivo = match.groups()
    try:
        data = datetime(int(anno), MESI_IT[mese.lower()], int(giorno),
                        int(ore), int(minuti), int(secondi))
        return data, dispositivo.upper()
    except (KeyError, ValueError):
        return None


def carica_registro():
    try:
        with FILE_REGISTRO.open(encoding="utf-8") as file:
            coppie = json.load(file)["coppie"]
    except FileNotFoundError:
        return set()
    if not isinstance(coppie, list) or any(
        not isinstance(coppia, list) or len(coppia) != 2
        or not all(isinstance(nome, str) for nome in coppia)
        for coppia in coppie
    ):
        raise ValueError(f"Registro delle coppie non valido: {FILE_REGISTRO}")
    return {tuple(coppia) for coppia in coppie}


def salva_registro(processate):
    with TemporaryDirectory(dir=FILE_REGISTRO.parent) as temporanea:
        percorso = Path(temporanea) / FILE_REGISTRO.name
        scrivi_json(percorso, {"coppie": sorted(processate)})
        percorso.replace(FILE_REGISTRO)


def leggi_candidati(percorsi, estensione, parser, nomi_usati):
    candidati = []
    for percorso in sorted(percorsi):
        if not percorso.is_file() or percorso.suffix.lower() != estensione:
            continue
        if percorso.name.casefold() in nomi_usati:
            continue
        dati = parser(percorso)
        if dati is None:
            print(f"  [!] Nome file non riconosciuto, ignorato: {percorso.name}")
            continue
        orario, dispositivo = dati
        candidati.append((percorso, orario, dispositivo))
    return candidati


def trova_coppie(cartellacsv, cartellagpx, processate=None):
    """Abbina i file disponibili, dando precedenza alla distanza minore."""
    processate = processate or set()
    usati_csv = {csv.casefold() for csv, _ in processate}
    usati_gpx = {gpx.casefold() for _, gpx in processate}
    cartellacsv, cartellagpx = Path(cartellacsv), Path(cartellagpx)
    candidati_csv = leggi_candidati(
        [*cartellacsv.glob("*"), *cartellacsv.glob("*/*")],
        ".csv", parse_csv_filename, usati_csv,
    )
    candidati_gpx = leggi_candidati(
        cartellagpx.glob("*"), ".gpx", parse_gpx_filename, usati_gpx,
    )

    limite = timedelta(minutes=DELTA_MAX_MINUTI)
    possibili = []
    for percorso_csv, orario_csv, sensore_csv in candidati_csv:
        for percorso_gpx, orario_gpx, sensore_gpx in candidati_gpx:
            delta = abs(orario_csv - orario_gpx)
            if sensore_csv == sensore_gpx and delta <= limite:
                possibili.append((delta, percorso_csv, percorso_gpx, sensore_csv))

    coppie = []
    for delta, percorso_csv, percorso_gpx, dispositivo in sorted(possibili):
        nome_csv = percorso_csv.name.casefold()
        nome_gpx = percorso_gpx.name.casefold()
        if nome_csv in usati_csv or nome_gpx in usati_gpx:
            continue
        usati_csv.add(nome_csv)
        usati_gpx.add(nome_gpx)
        coppie.append((percorso_csv, percorso_gpx, delta, dispositivo))
    return coppie


def correggi_csv(csv_path, orario_nome):
    """Corregge lo scarto di un'ora del logger e conserva le colonne originali."""
    righe = []
    delta = timedelta()
    with csv_path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        header = reader.fieldnames or []
        mancanti = sorted({"ladata", "orario", *MISURAZIONI} - set(header))
        if mancanti:
            raise ValueError(f"Colonne CSV mancanti: {', '.join(mancanti)}")
        for riga in reader:
            giorno, mese, anno = map(int, riga["ladata"].split("/"))
            ore, minuti, secondi = map(int, riga["orario"].split(":"))
            originale = datetime(anno, mese, giorno, ore, minuti, secondi)
            if not righe:
                offset = orario_nome - originale
                if abs(offset) > timedelta(minutes=45):
                    delta = timedelta(hours=1 if offset > timedelta() else -1)
            corretto = originale + delta
            riga["ladata"] = f"{corretto.day}/{corretto.month}/{corretto.year}"
            riga["orario"] = corretto.strftime("%H:%M:%S")
            riga["datetime"] = corretto
            righe.append(riga)
    if not righe:
        raise ValueError("Il CSV non contiene misurazioni")
    return righe, header


def scrivi_csv_corretto(righe, header, path_output):
    with path_output.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=header, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(righe)


def parse_iso_utc(testo):
    orario = datetime.fromisoformat(testo.strip().replace("Z", "+00:00"))
    if orario.tzinfo is None:
        raise ValueError(f"Timestamp GPX senza fuso orario: {testo}")
    return orario.astimezone(timezone.utc).replace(tzinfo=None)


def elabora_gpx(gpx_path):
    """Allinea l'orario locale dei punti al nome della sessione Geo Tracker."""
    tree = ET.parse(gpx_path)
    root = tree.getroot()
    nome_sessione = root.findtext("gpx:metadata/gpx:name", default="", namespaces=NS).strip()
    tempo_metadati = root.findtext("gpx:metadata/gpx:time", default="", namespaces=NS)
    match = re.match(
        r"(\d{1,2}) ([a-zA-Z]{3}) (\d{4}),? (\d{1,2}):(\d{1,2}):(\d{1,2})",
        nome_sessione,
    )
    if match is None:
        raise ValueError(f"Nome di sessione GPX non riconosciuto: {nome_sessione!r}")
    giorno, mese, anno, ore, minuti, secondi = match.groups()
    orario_locale = datetime(int(anno), MESI_IT[mese.lower()], int(giorno),
                            int(ore), int(minuti), int(secondi))
    offset = orario_locale - parse_iso_utc(tempo_metadati).replace(microsecond=0)
    fuso = timezone(offset)

    punti = []
    for trkpt in root.findall(".//gpx:trkpt", NS):
        time_el = trkpt.find("gpx:time", NS)
        if time_el is None or not time_el.text:
            continue
        orario = parse_iso_utc(time_el.text) + offset
        time_el.text = orario.replace(tzinfo=fuso).isoformat()
        ele = trkpt.findtext("gpx:ele", namespaces=NS)
        punti.append({
            "lat": float(trkpt.attrib["lat"]),
            "lon": float(trkpt.attrib["lon"]),
            "ele": float(ele) if ele is not None else None,
            "datetime": orario,
        })

    if not punti:
        raise ValueError("Il GPX non contiene punti con orario")
    return tree, punti, nome_sessione


def misura(punto, valori, id_path):
    return {
        "timestamp": punto["datetime"].isoformat(),
        "misurazioni": valori,
        "id_path": id_path,
        "geom": {"type": "Point", "coordinates": [punto["lon"], punto["lat"]]},
    }


def aggrega_intervallo(inizio, misure, id_path):
    valori = {}
    for chiave in (*MISURAZIONI, "Altitude"):
        campioni = [m["misurazioni"][chiave] for m in misure if m["misurazioni"][chiave] is not None]
        valori[chiave] = round(mean(campioni), 2) if campioni else None
    coordinate = [m["geom"]["coordinates"] for m in misure]
    longitudini, latitudini = zip(*coordinate)
    return misura({
        "datetime": inizio,
        "lon": round(mean(longitudini), 8),
        "lat": round(mean(latitudini), 8),
    }, valori, id_path)


def crea_geojson(punti_gpx, righe_csv, tolleranza_secondi, dispositivo, id_path):
    righe = sorted(righe_csv, key=lambda riga: riga["datetime"])
    timestamps = [riga["datetime"] for riga in righe]
    dati = []
    medie = []
    intervallo = timedelta(minutes=2)
    punti = sorted(punti_gpx, key=lambda punto: punto["datetime"])
    inizio_traccia = punti[0]["datetime"]
    inizio_intervallo = None
    misure_intervallo = []
    for punto in punti:
        orario = punto["datetime"]
        indice = bisect_left(timestamps, orario)
        candidati = [i for i in (indice - 1, indice) if 0 <= i < len(righe)]
        if not candidati:
            continue
        migliore = min(candidati, key=lambda i: abs(timestamps[i] - orario))
        if abs(timestamps[migliore] - orario).total_seconds() > tolleranza_secondi:
            continue

        valori = {chiave: utils.parse_number(righe[migliore][chiave]) for chiave in MISURAZIONI}
        if not all(isfinite(valore) for valore in valori.values()):
            raise ValueError(f"Valore CSV non finito alle {timestamps[migliore]}")
        valori["Altitude"] = punto["ele"]
        campione = misura(punto, valori, id_path)
        dati.append(campione)

        inizio = inizio_traccia + ((orario - inizio_traccia) // intervallo) * intervallo
        if inizio != inizio_intervallo:
            if misure_intervallo:
                medie.append(aggrega_intervallo(inizio_intervallo, misure_intervallo, id_path))
            inizio_intervallo = inizio
            misure_intervallo = []
        misure_intervallo.append(campione)

    if misure_intervallo:
        medie.append(aggrega_intervallo(inizio_intervallo, misure_intervallo, id_path))

    sensore = {"codice": int(dispositivo[1:]), "is_mobile": True}
    return {**sensore, "data": dati}, {**sensore, "data": medie}


def scrivi_json(percorso, dati):
    with percorso.open("w", encoding="utf-8") as file:
        json.dump(dati, file, ensure_ascii=False, indent=2, allow_nan=False)


def percorsi_output(base):
    return (
        CARTELLA_OUTPUT / f"{base}_corretto.csv",
        CARTELLA_OUTPUT / f"{base}_corretto.gpx",
        CARTELLA_OUTPUT_JSON / f"{base}_1sec.json",
        CARTELLA_OUTPUT_JSON / f"{base}_2min.json",
    )


def salva_coppia(percorso_csv, percorso_gpx, dispositivo, processate):
    id_path = len(processate) + 1
    orario_nome, _ = parse_csv_filename(percorso_csv)
    righe, header = correggi_csv(percorso_csv, orario_nome)
    tree, punti, nome_sessione = elabora_gpx(percorso_gpx)
    dati, medie = crea_geojson(punti, righe, TOLLERANZA_MATCH_SECONDI, dispositivo, id_path)

    base = re.sub(r"[^0-9A-Za-z_-]", "_", nome_sessione)
    destinazioni = percorsi_output(base)
    if any(percorso.exists() for percorso in destinazioni):
        destinazioni = percorsi_output(f"{base}_{dispositivo}_{id_path}")
    if any(percorso.exists() for percorso in destinazioni):
        raise FileExistsError(f"Esistono già file di output per {nome_sessione}")

    coppia = (percorso_csv.name, percorso_gpx.name)
    with TemporaryDirectory(dir=CARTELLA) as temporanea:
        sorgenti = [Path(temporanea) / percorso.name for percorso in destinazioni]
        scrivi_csv_corretto(righe, header, sorgenti[0])
        tree.write(sorgenti[1], encoding="utf-8", xml_declaration=True)
        scrivi_json(sorgenti[2], dati)
        scrivi_json(sorgenti[3], medie)

        pubblicati = []
        try:
            for sorgente, destinazione in zip(sorgenti, destinazioni):
                sorgente.replace(destinazione)
                pubblicati.append(destinazione)
            salva_registro(processate | {coppia})
        except Exception:
            for percorso in pubblicati:
                percorso.unlink(missing_ok=True)
            raise
    processate.add(coppia)
    print(f"   {len(dati['data'])} punti a 1 secondo e {len(medie['data'])} intervalli a 2 minuti")


def elabora_nuove_coppie():
    # Le cartelle di input sono runtime data: possono mancare nel clone GitHub.
    (CARTELLA / "csv").mkdir(parents=True, exist_ok=True)
    (CARTELLA / "gpx").mkdir(parents=True, exist_ok=True)
    processate = carica_registro()
    coppie = trova_coppie(CARTELLA / "csv", CARTELLA / "gpx", processate)
    if not coppie:
        print("Nessuna coppia nuova da elaborare.")
        return 0

    for cartella in (CARTELLA_OUTPUT, CARTELLA_OUTPUT_JSON, CARTELLA_OUTPUT_MERGED):
        cartella.mkdir(parents=True, exist_ok=True)
    metadata = CARTELLA_OUTPUT_MERGED / "fashionuish_metadata.geojson"
    if not metadata.exists():
        scrivi_json(metadata, metadati_utils.metadati_dict())

    errori = 0
    for percorso_csv, percorso_gpx, _, dispositivo in coppie:
        print(f"-> {percorso_csv.name} <-> {percorso_gpx.name} ({dispositivo})")
        try:
            salva_coppia(percorso_csv, percorso_gpx, dispositivo, processate)
        except Exception:
            errori += 1
            traceback.print_exc()
    print(f"Coppie elaborate: {len(coppie) - errori}/{len(coppie)}")
    return int(errori > 0)


def main():
    blocco = CARTELLA / "_correzione_in_corso"
    try:
        blocco.mkdir()
    except FileExistsError:
        raise SystemExit(f"Correzione già avviata. Cartella di blocco: {blocco}") from None
    try:
        return elabora_nuove_coppie()
    finally:
        blocco.rmdir()


if __name__ == "__main__":
    raise SystemExit(main())
