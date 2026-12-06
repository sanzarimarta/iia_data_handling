"""Scarica gli allegati CSV e GPX dalla Posta in arrivo via Microsoft Graph.

L'utente autorizza una volta la casella fashionuish-data@outlook.it nel browser.
I token vengono conservati nella cache Windows protetta con DPAPI.
"""

import argparse
import base64
import filecmp
import html
import json
import os
import re
import sys
from datetime import datetime
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory

import msal
import requests
from msal_extensions import PersistedTokenCache, build_encrypted_persistence

CARTELLA_PROGETTO = Path(__file__).resolve().parent
CARTELLA_TESTI = CARTELLA_PROGETTO / "email_scaricate" / "testi"
CARTELLA_DATI = CARTELLA_PROGETTO / "dati"
ACCOUNT_OUTLOOK = "fashionuish-data@outlook.it"
CLIENT_ID_ENV = "OUTLOOK_CLIENT_ID"
AUTHORITY = "https://login.microsoftonline.com/consumers"
SCOPES = ["User.Read", "Mail.ReadWrite"]
GRAPH = "https://graph.microsoft.com/v1.0"
MAX_EMAIL_PER_RUN = 50
RE_DISPOSITIVO = re.compile(r"E[1-9][0-9]*", re.IGNORECASE)
RE_SUFFISSO_DISPOSITIVO = re.compile(r"_E[1-9][0-9]*$", re.IGNORECASE)


class TestoHTML(HTMLParser):
    """Estrae testo leggibile dal corpo HTML dei messaggi."""

    def __init__(self):
        super().__init__()
        self.parti = []

    def handle_data(self, data):
        if data.strip():
            self.parti.append(data.strip())


def nome_file_sicuro(testo, lunghezza_max=80):
    pulito = re.sub(r'[\\/*?:"<>|\x00-\x1f]+', "_", testo or "").strip()
    pulito = re.sub(r"\s+", "_", pulito)
    return pulito[:lunghezza_max].rstrip(" .") or "senza_oggetto"


def data_file(messaggio):
    valore = messaggio.get("receivedDateTime", "")
    try:
        data = datetime.fromisoformat(valore.replace("Z", "+00:00"))
        return data.astimezone().strftime("%Y-%m-%d_%H-%M-%S")
    except (ValueError, TypeError):
        return "data_sconosciuta"


def testo_corpo(messaggio):
    body = messaggio.get("body") or {}
    contenuto = body.get("content") or ""
    if body.get("contentType", "").casefold() == "html":
        parser = TestoHTML()
        parser.feed(contenuto)
        return "\n".join(parser.parti)
    return html.unescape(contenuto)


def salva_testo(messaggio):
    mittente = (messaggio.get("from") or {}).get("emailAddress") or {}
    indirizzo = mittente.get("address", "sconosciuto")
    nome = mittente.get("name", "")
    oggetto = messaggio.get("subject") or ""
    CARTELLA_TESTI.mkdir(parents=True, exist_ok=True)
    percorso = CARTELLA_TESTI / (
        f"{data_file(messaggio)}_{nome_file_sicuro(indirizzo, 40)}_"
        f"{nome_file_sicuro(oggetto)}.txt"
    )
    if percorso.exists():
        return
    contenuto = (
        f"Oggetto: {oggetto}\nDa: {nome} <{indirizzo}>\n"
        f"Data: {messaggio.get('receivedDateTime', '')}\n\n---\n\n"
        f"{testo_corpo(messaggio)}"
    )
    with TemporaryDirectory(dir=CARTELLA_TESTI) as temporanea:
        temporaneo = Path(temporanea) / percorso.name
        temporaneo.write_text(contenuto, encoding="utf-8")
        temporaneo.replace(percorso)
    print(f"   testo salvato in: {percorso}")


def salva_allegato(nome_file, contenuto, cartella):
    cartella.mkdir(parents=True, exist_ok=True)
    destinazione = cartella / nome_file
    with TemporaryDirectory(dir=cartella) as temporanea:
        sorgente = Path(temporanea) / nome_file
        sorgente.write_bytes(contenuto)
        if destinazione.exists():
            if filecmp.cmp(sorgente, destinazione, shallow=False):
                print(f"   allegato già presente: {destinazione}")
                return False
            raise FileExistsError(f"allegato omonimo con contenuto diverso: {destinazione}")
        sorgente.replace(destinazione)
    print(f"   allegato salvato in: {destinazione}")
    return True


def classifica_allegato(nome_file, dispositivo):
    estensione = Path(nome_file).suffix.lower()
    if estensione == ".csv":
        return estensione, CARTELLA_DATI / "csv" / dispositivo
    if estensione == ".gpx":
        return estensione, CARTELLA_DATI / "gpx"
    return None


def salva_allegati(messaggio, dispositivo, allegati):
    supportati = []
    for allegato in allegati:
        tipo = str(allegato.get("@odata.type", "")).casefold().lstrip("#")
        if tipo != "microsoft.graph.fileattachment":
            continue
        nome_originale = allegato.get("name") or ""
        classificazione = classifica_allegato(nome_originale, dispositivo)
        if classificazione is None:
            print(f"   allegato ignorato (formato non supportato): {nome_originale}")
            continue
        contenuto = allegato.get("contentBytes")
        if contenuto is None:
            raise ValueError(f"contenuto non disponibile per l'allegato {nome_originale}")
        estensione, cartella = classificazione
        percorso = Path(nome_originale)
        base = nome_file_sicuro(percorso.stem, 200)
        suffisso = RE_SUFFISSO_DISPOSITIVO.search(base)
        if suffisso:
            if suffisso[0][1:].upper() != dispositivo:
                raise ValueError(f"dispositivo dell'allegato diverso dall'oggetto: {nome_originale}")
            base = base[:suffisso.start()]
        supportati.append((f"{base}_{dispositivo}{estensione}", base64.b64decode(contenuto), cartella))

    if not supportati:
        print("   nessun allegato CSV o GPX")
        return False
    salva_testo(messaggio)
    for nome, contenuto, cartella in supportati:
        salva_allegato(nome, contenuto, cartella)
    return True


def richiesta_graph(sessione, metodo, percorso, **kwargs):
    url = percorso if percorso.startswith("https://") else f"{GRAPH}{percorso}"
    risposta = sessione.request(metodo, url, timeout=60, **kwargs)
    if not risposta.ok:
        try:
            dettaglio = risposta.json().get("error", {}).get("message", risposta.text)
        except ValueError:
            dettaglio = risposta.text
        raise RuntimeError(f"Microsoft Graph ({risposta.status_code}): {dettaglio}")
    if risposta.status_code == 204 or not risposta.content:
        return None
    return risposta.json()


def crea_sessione(richiedi_accesso):
    client_id = os.environ.get(CLIENT_ID_ENV, "").strip()
    config_path = CARTELLA_PROGETTO / "config.json"
    if not client_id and config_path.is_file():
        try:
            client_id = str(json.loads(config_path.read_text(encoding="utf-8")).get("client_id", "")).strip()
        except (OSError, json.JSONDecodeError) as errore:
            raise SystemExit(f"Configurazione non leggibile in {config_path}: {errore}") from errore
    if not client_id:
        raise SystemExit(
            "Manca l'ID applicazione Microsoft. Copia config.example.json in config.json, "
            "inserisci il client_id e segui le istruzioni nel README."
        )
    if client_id == "INSERISCI_CLIENT_ID_MICROSOFT":
        raise SystemExit("Inserisci in config.json l'ID applicazione Microsoft al posto del valore di esempio.")
    cache_dir = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "iia_data_handling_outlook"
    cache_dir.mkdir(parents=True, exist_ok=True)
    try:
        persistenza = build_encrypted_persistence(str(cache_dir / "token_cache.bin"))
        cache = PersistedTokenCache(persistenza)
    except Exception as errore:
        raise SystemExit(f"Impossibile inizializzare la cache protetta dei token: {errore}") from errore

    app = msal.PublicClientApplication(client_id, authority=AUTHORITY, token_cache=cache)
    account = next(
        (a for a in app.get_accounts() if a.get("username", "").casefold() == ACCOUNT_OUTLOOK),
        None,
    )
    risultato = app.acquire_token_silent(SCOPES, account=account) if account else None
    if richiedi_accesso or not risultato:
        try:
            risultato = app.acquire_token_interactive(
                scopes=SCOPES,
                prompt="select_account" if richiedi_accesso else None,
                login_hint=ACCOUNT_OUTLOOK,
                parent_window_handle=0,
            )
        except Exception as errore:
            raise SystemExit(f"Accesso Microsoft non completato: {errore}") from errore
    if not risultato or "access_token" not in risultato:
        dettaglio = (risultato or {}).get("error_description") or (risultato or {}).get("error")
        raise SystemExit(f"Autenticazione Microsoft non riuscita: {dettaglio or 'nessun token ricevuto'}")

    sessione = requests.Session()
    sessione.headers.update({"Authorization": f"Bearer {risultato['access_token']}", "Accept": "application/json"})
    profilo = richiesta_graph(sessione, "GET", "/me?$select=mail,userPrincipalName,displayName")
    indirizzi = {str(profilo.get(campo) or "").strip().casefold() for campo in ("mail", "userPrincipalName")}
    if ACCOUNT_OUTLOOK not in indirizzi:
        raise SystemExit(
            "Hai effettuato l'accesso con una casella diversa. "
            f"Casella richiesta: {ACCOUNT_OUTLOOK}; account Microsoft: "
            f"{profilo.get('mail') or profilo.get('userPrincipalName') or 'indirizzo non disponibile'}. "
            "Ripeti con --richiedi-accesso e seleziona la casella corretta."
        )
    print(f"Accesso verificato per {ACCOUNT_OUTLOOK}.")
    return sessione


def elabora_inbox(sessione):
    url = "/me/mailFolders/inbox/messages?$filter=isRead%20eq%20false&$select=id,subject,receivedDateTime,from,body,hasAttachments&$orderby=receivedDateTime%20desc&$top=50"
    messaggi = []
    while url and len(messaggi) < MAX_EMAIL_PER_RUN:
        pagina = richiesta_graph(sessione, "GET", url)
        for messaggio in pagina.get("value", []):
            oggetto = (messaggio.get("subject") or "").strip()
            if RE_DISPOSITIVO.fullmatch(oggetto):
                messaggi.append((messaggio, oggetto.upper()))
                if len(messaggi) >= MAX_EMAIL_PER_RUN:
                    break
        url = pagina.get("@odata.nextLink") if len(messaggi) < MAX_EMAIL_PER_RUN else None

    if not messaggi:
        print("Nessuna email non letta con un dispositivo nell'oggetto.")
        return
    for messaggio, dispositivo in messaggi:
        oggetto = messaggio.get("subject") or ""
        print(f"-> {oggetto}")
        try:
            allegati = []
            if messaggio.get("hasAttachments"):
                pagina = richiesta_graph(
                    sessione,
                    "GET",
                    # contentBytes è un campo specifico di fileAttachment e la
                    # raccolta espone il tipo generico attachment: evitare $select.
                    f"/me/messages/{messaggio['id']}/attachments?$top=100",
                )
                allegati.extend(pagina.get("value", []))
                while pagina.get("@odata.nextLink"):
                    pagina = richiesta_graph(sessione, "GET", pagina["@odata.nextLink"])
                    allegati.extend(pagina.get("value", []))
            if not salva_allegati(messaggio, dispositivo, allegati):
                continue
            richiesta_graph(
                sessione,
                "PATCH",
                f"/me/messages/{messaggio['id']}",
                json={"subject": f"{oggetto} Processed", "isRead": True},
            )
            print("   segnata come letta")
        except Exception as errore:
            print(f"   [!] Elaborazione incompleta: {errore}")


def main():
    parser = argparse.ArgumentParser(description="Legge gli allegati supportati dalla Posta in arrivo Outlook.")
    parser.add_argument(
        "--richiedi-accesso",
        action="store_true",
        help="riapre l'accesso Microsoft e permette di selezionare la casella autorizzata",
    )
    args = parser.parse_args()
    try:
        print("Connessione diretta alla casella Microsoft Graph...")
        sessione = crea_sessione(args.richiedi_accesso)
        print(f"Apertura della Posta in arrivo di {ACCOUNT_OUTLOOK}...")
        elabora_inbox(sessione)
    except requests.RequestException as errore:
        raise SystemExit(f"Errore di rete durante la comunicazione con Microsoft Graph: {errore}") from errore


if __name__ == "__main__":
    main()
