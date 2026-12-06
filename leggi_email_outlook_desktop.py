"""Scarica gli allegati CSV e GPX dalle email non lette di Outlook classico.

Richiede Windows, Outlook classico con un profilo configurato e pywin32.
L'oggetto identifica il dispositivo, per esempio E1 o E3. I CSV vengono
salvati in dati/csv/<dispositivo> e i GPX in dati/gpx.
"""

import filecmp
import argparse
import re
from pathlib import Path
from tempfile import TemporaryDirectory

CARTELLA_PROGETTO = Path(__file__).resolve().parent
CARTELLA_TESTI = CARTELLA_PROGETTO / "email_scaricate" / "testi"
CARTELLA_DATI = CARTELLA_PROGETTO / "dati"

MAX_EMAIL_PER_RUN = 50
OL_FOLDER_INBOX = 6
OL_MAIL_ITEM = 43
RE_DISPOSITIVO = re.compile(r"E[1-9][0-9]*", re.IGNORECASE)
RE_SUFFISSO_DISPOSITIVO = re.compile(r"_E[1-9][0-9]*$", re.IGNORECASE)


def nome_file_sicuro(testo, lunghezza_max=80):
    """Normalizza una parte di nome file per Windows."""
    pulito = re.sub(r'[\\/*?:"<>|\x00-\x1f]+', "_", testo or "").strip()
    pulito = re.sub(r"\s+", "_", pulito)
    return pulito[:lunghezza_max].rstrip(" .") or "senza_oggetto"


def salva_testo(mail):
    data = mail.ReceivedTime.strftime("%Y-%m-%d_%H-%M-%S")
    mittente = nome_file_sicuro(mail.SenderEmailAddress, 40)
    oggetto = nome_file_sicuro(mail.Subject)
    CARTELLA_TESTI.mkdir(parents=True, exist_ok=True)
    percorso = CARTELLA_TESTI / f"{data}_{mittente}_{oggetto}.txt"
    if percorso.exists():
        return

    contenuto = (
        f"Oggetto: {mail.Subject}\n"
        f"Da: {mail.SenderName} <{mail.SenderEmailAddress}>\n"
        f"Data: {mail.ReceivedTime}\n\n---\n\n"
        f"{mail.Body or ''}"
    )
    with TemporaryDirectory(dir=CARTELLA_TESTI) as temporanea:
        testo = Path(temporanea) / percorso.name
        testo.write_text(contenuto, encoding="utf-8")
        testo.replace(percorso)
    print(f"   testo salvato in: {percorso}")


def salva_allegato(allegato, cartella, nome):
    cartella.mkdir(parents=True, exist_ok=True)
    destinazione = cartella / nome
    with TemporaryDirectory(dir=cartella) as temporanea:
        sorgente = Path(temporanea) / nome
        allegato.SaveAsFile(str(sorgente))
        if destinazione.exists():
            if filecmp.cmp(sorgente, destinazione, shallow=False):
                print(f"   allegato già presente: {destinazione}")
                return False
            raise FileExistsError(f"allegato omonimo con contenuto diverso: {destinazione}")
        sorgente.rename(destinazione)
    print(f"   allegato salvato in: {destinazione}")
    return True


def classifica_allegato(nome_file, dispositivo):
    """Restituisce il tipo e la cartella di destinazione in base all'estensione."""
    estensione = Path(nome_file).suffix.lower()
    if estensione == ".csv":
        return estensione, CARTELLA_DATI / "csv" / dispositivo
    if estensione == ".gpx":
        return estensione, CARTELLA_DATI / "gpx"
    return None


def elabora_email(mail, dispositivo):
    allegati = []
    for allegato in mail.Attachments:
        nome_originale = allegato.FileName
        classificazione = classifica_allegato(nome_originale, dispositivo)
        if classificazione is None:
            print(f"   allegato ignorato (formato non supportato): {nome_originale}")
            continue
        estensione, cartella = classificazione

        percorso = Path(nome_originale)
        base = nome_file_sicuro(percorso.stem, 200)
        suffisso = RE_SUFFISSO_DISPOSITIVO.search(base)
        if suffisso:
            if suffisso[0][1:].upper() != dispositivo:
                raise ValueError(f"dispositivo dell'allegato diverso dall'oggetto: {allegato.FileName}")
            base = base[:suffisso.start()]

        allegati.append((allegato, cartella, f"{base}_{dispositivo}{estensione}"))

    if not allegati:
        print("   nessun allegato CSV o GPX")
        return False

    salva_testo(mail)
    for allegato, cartella, nome in allegati:
        salva_allegato(allegato, cartella, nome)
    return True


def elabora_inbox(inbox):
    items = inbox.Items.Restrict("[Unread] = True")
    items.Sort("[ReceivedTime]", True)

    # La raccolta Outlook cambia quando una mail viene marcata come letta.
    selezione = []
    for mail in items:
        if mail.Class != OL_MAIL_ITEM:
            continue
        oggetto = (mail.Subject or "").strip()
        if RE_DISPOSITIVO.fullmatch(oggetto):
            selezione.append((mail, oggetto.upper()))
            if len(selezione) >= MAX_EMAIL_PER_RUN:
                break

    if not selezione:
        print("Nessuna email non letta con un dispositivo nell'oggetto.")
        return

    for mail, dispositivo in selezione:
        oggetto = mail.Subject
        print(f"-> {oggetto}")
        try:
            if not elabora_email(mail, dispositivo):
                continue
            try:
                mail.Subject = f"{oggetto} Processed"
                mail.UnRead = False
                mail.Save()
            except Exception:
                mail.Subject = oggetto
                mail.UnRead = True
                raise
            print("   segnata come letta")
        except Exception as errore:
            print(f"   [!] Elaborazione incompleta: {errore}")


def main():
    parser = argparse.ArgumentParser(description="Legge gli allegati supportati dalla Posta in arrivo Outlook.")
    parser.add_argument(
        "--richiedi-accesso",
        action="store_true",
        help="mostra la finestra MAPI per selezionare/confermare il profilo Outlook",
    )
    args = parser.parse_args()

    try:
        from win32com.client import Dispatch
    except ImportError:
        raise SystemExit("Servono Windows, Outlook classico e pywin32.") from None

    print("Connessione a Outlook...")
    outlook = Dispatch("Outlook.Application").GetNamespace("MAPI")
    if args.richiedi_accesso:
        print("Completa la selezione del profilo Outlook nella finestra visualizzata.")
        outlook.Logon("", "", True, True)
    elabora_inbox(outlook.GetDefaultFolder(OL_FOLDER_INBOX))


if __name__ == "__main__":
    main()
