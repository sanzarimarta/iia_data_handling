# Gestione dati ambientali da Outlook

Script Windows per leggere da Outlook classico gli allegati CSV e GPX ricevuti via email, abbinarli per dispositivo e orario e generare i file JSON aggregati.

## Requisiti

- Windows e Outlook classico con il profilo dell'account già configurato.
- Python 3.10 o successivo.
- Git (facoltativo, per versionamento e pubblicazione su GitHub).

Installa la dipendenza Python nella stessa installazione usata per l'avvio:

```powershell
python -m pip install -r requirements.txt
```

L'accesso alle email usa Outlook classico tramite `pywin32`; lo script non contiene password o token.

## Avvio

Apri Outlook classico, accedi all'account corretto e attendi la sincronizzazione della Posta in arrivo. Poi da PowerShell:

```powershell
Set-Location "C:\Users\Acer\Documents\Projects\iia_data_handling_outlook"
python .\aggiorna_dati_outlook.py
```

Per chiedere a Outlook di mostrare la selezione del profilo MAPI:

```powershell
python .\aggiorna_dati_outlook.py --richiedi-accesso
```

Per mostrare la finestra del profilo occorre chiudere prima Outlook classico. L'opzione non forza una nuova richiesta di password Microsoft; eventuali richieste di accesso o verifica vengono gestite da Outlook.

## Email e allegati

Il lettore esamina le email non lette nella Posta in arrivo del profilo predefinito. L'oggetto deve essere il codice dispositivo, per esempio `E1` o `E3`; vengono considerate fino a 50 email per esecuzione. Riconosce il formato dall'estensione del nome allegato (anche maiuscola):

- `.csv` → `dati/csv/<dispositivo>/`
- `.gpx` → `dati/gpx/`
- altre estensioni → ignorate e segnalate nel terminale

Dopo il salvataggio degli allegati supportati, l'email viene marcata come letta e il suffisso `Processed` viene aggiunto all'oggetto. Gli allegati con nomi già presenti e contenuto identico non vengono duplicati; un conflitto di contenuto viene segnalato e lascia l'email non letta.

## Elaborazione e risultati

Il comando principale avvia in sequenza il lettore Outlook, `dati/correggi_csv_gpx.py` e, se ci sono JSON di sessione, `dati/merge_json.py`. Le coppie CSV-GPX devono appartenere allo stesso dispositivo e avere timestamp entro 30 minuti. Il registro delle coppie elaborate viene creato al primo uso in `dati/_processati.json`.

Gli output sono salvati in `dati/corretti/`, `dati/json/` e `dati/merged/`. I due merge principali sono `measurements_merged_1sec.json` e `measurements_merged.json`.

## Struttura

```text
aggiorna_dati_outlook.py       avvia la procedura completa
leggi_email_outlook_desktop.py legge e classifica gli allegati Outlook
requirements.txt              dipendenze Python
dati/
  correggi_csv_gpx.py          abbina e trasforma le coppie
  merge_json.py                aggiorna i JSON aggregati
  src/                         moduli di supporto necessari
  csv/                          CSV per dispositivo (input)
  gpx/                          tracce GPX (input)
  corretti/ json/ merged/       output generati
```

I file reali in `dati/csv`, `dati/gpx` e gli output generati sono esclusi da Git per evitare di pubblicare dati di misurazione. La configurazione dei metadati in `dati/src/metadati_utils.py` include coordinate geografiche del progetto: verifica che siano adatte alla condivisione prima di pubblicare il repository.

## Uso diretto

Per scaricare gli allegati senza avviare l'elaborazione dei dati:

```powershell
python .\leggi_email_outlook_desktop.py
```

Per visualizzare le opzioni disponibili:

```powershell
python .\aggiorna_dati_outlook.py --help
```

## Crediti

Questo progetto è stato creato in collaborazione con l'Istituto di Tecnologie e Intelligenza Ambientale (ITIAm) [https://www.cnr.it/it/istituto/046/istituto-di-tecnologie-e-intelligenza-ambientale-itiam](https://www.cnr.it/it/istituto/046/istituto-di-tecnologie-e-intelligenza-ambientale-itiam)
