# Gestione dati ambientali da Outlook

Il progetto legge gli allegati CSV e GPX dalla Posta in arrivo di `fashionuish-data@outlook.it`, li organizza per dispositivo e genera JSON aggregati. Si collega direttamente a Microsoft Graph e non richiede Outlook classico.

## Requisiti

- Windows 10 o successivo e Python 3.10 o successivo.
- Per scegliere `--email si`: un'app Microsoft Entra registrata per account personali, con permessi delegati Microsoft Graph `User.Read` e `Mail.ReadWrite`.
- Per scegliere `--email no`: nessuna registrazione Microsoft o autenticazione email è necessaria.

## Configurazione iniziale: passaggi richiesti all'utente

Completa i passaggi relativi a Microsoft solo se userai `--email si`. Con `--email no` puoi saltare la registrazione e l'autorizzazione della casella. L'accesso alla casella deve essere approvato dall'utente nel browser; non condividere password o codici di verifica.

### 1. Registrare l'app Microsoft (una volta per il progetto)

1. Apri il [portale Microsoft Entra](https://entra.microsoft.com/) e accedi con l'account fashionuish-data@outlook.it, inoltre assicurati che l'account possa registrare applicazioni.
2. Vai in **Identità > Applicazioni > Registrazioni app** e seleziona **Nuova registrazione**.
3. Nome: `iia_data_handling_outlook`. Tipo di account: **Account Microsoft personali** (oppure account organizzativi e personali, se necessario).
4. Seleziona **Registra** e copia l'**ID applicazione (client)** dalla pagina Panoramica.
5. In **Autenticazione**, aggiungi la piattaforma **Applicazioni mobili e desktop** e l'URI di reindirizzamento `http://localhost`.
6. In **Autenticazione > Impostazioni avanzate**, abilita **Consenti flussi client pubblici**.
7. In **Autorizzazioni API**, aggiungi Microsoft Graph con permessi delegati `User.Read` e `Mail.ReadWrite`. Non creare un segreto client. Approva eventuali richieste solo dopo aver verificato i permessi mostrati.

Riferimenti Microsoft: [tipi di account](https://learn.microsoft.com/en-us/entra/identity-platform/v2-supported-account-types), [registrazione app Graph](https://learn.microsoft.com/en-us/graph/auth-register-app-v2), [autenticazione MSAL interattiva](https://learn.microsoft.com/en-us/entra/msal/python/getting-started/acquiring-tokens). `Mail.ReadWrite` delegato è disponibile anche per account Microsoft personali.

> L'app OAuth consente di leggere le email e modificare oggetto e stato letto nella casella autorizzata. Non usa la password Microsoft e non richiede un segreto client.

### 2. Installare il progetto e configurare l'ID applicazione

Apri PowerShell e installa le dipendenze:

```powershell
Set-Location "C:\Users\Acer\Documents\Projects\iia_data_handling_outlook"
python -m pip install -r requirements.txt
```

Crea la configurazione locale, ignorata da Git:

```powershell
Copy-Item .\config.example.json .\config.json
notepad .\config.json
```

Sostituisci `INSERISCI_CLIENT_ID_MICROSOFT` con l'ID applicazione copiato al passaggio 1 e salva. Non inserire password, segreti client o token. Se il portale non consente di registrare app, chi gestisce il tenant Microsoft dovrà registrarla e fornirti l'ID.

### 3. Accedere e autorizzare la casella al primo avvio

Esegui:

```powershell
python .\aggiorna_dati.py --email si
```

Nel browser, accedi a Microsoft con **fashionuish-data@outlook.it**, completa eventuali verifiche in due passaggi e approva i permessi richiesti. Il programma controlla l'indirizzo e interrompe la lettura se hai scelto una casella diversa. La sessione viene salvata nella cache utente Windows protetta da DPAPI. Nei normali avvii successivi non serve ripetere l'accesso, salvo che Microsoft lo richieda.

## Avvii

Il parametro `--email` è obbligatorio e accetta `si` oppure `no`.

- Usa la casella email e poi elabora i dati:

  ```powershell
  python .\aggiorna_dati.py --email si
  ```

- Salta l'accesso email e usa i CSV/GPX già presenti in `dati/`:

  ```powershell
  python .\aggiorna_dati.py --email no
  ```

Per scegliere nuovamente la casella o rinnovare il consenso, aggiungi `--richiedi-accesso` a `--email si`:

```powershell
python .\aggiorna_dati.py --email si --richiedi-accesso
```

La cache protetta è in `%LOCALAPPDATA%\iia_data_handling_outlook\token_cache.bin`. Puoi eliminarla per richiedere un nuovo accesso.

## Email e allegati

Vengono esaminati solo i messaggi non letti della Posta in arrivo della casella autorizzata, fino a 50 per esecuzione. L'oggetto deve essere il codice dispositivo, per esempio `E1` o `E3`.

- `.csv` → `dati/csv/<dispositivo>/`
- `.gpx` → `dati/gpx/`
- altre estensioni → ignorate e segnalate

Dopo aver salvato gli allegati supportati, il programma aggiunge `Processed` all'oggetto e marca il messaggio come letto. Se il salvataggio fallisce, il messaggio resta non letto. Allegati omonimi identici non vengono duplicati; contenuti diversi generano un conflitto.

Le cartelle `dati/csv/` e `dati/gpx/` vengono create automaticamente all'avvio dell'elaborazione se non esistono, quindi non è necessario mantenerle nella repository con file `.gitkeep`. Con `--email no`, dopo averle create inserisci i CSV in `dati/csv/<dispositivo>/` e i GPX direttamente in `dati/gpx/`.

## Elaborazione e output generati

Il comando principale avvia `dati/correggi_csv_gpx.py` dopo la lettura delle email (se `--email si`) oppure direttamente sui file presenti nelle cartelle locali (se `--email no`). Abbina CSV e GPX dello stesso dispositivo con orari distanti al massimo 30 minuti. Le coppie già elaborate vengono registrate in `dati/_processati.json` e non vengono elaborate di nuovo.

### Output per ogni coppia CSV-GPX

I risultati della correzione sono creati in `dati/corretti/`:

- `<sessione>_corretto.csv`: CSV con data e orario corretti e colonne originali conservate.
- `<sessione>_corretto.gpx`: traccia GPX con i timestamp dei punti allineati all'orario locale della sessione.

I file JSON per sessione sono creati in `dati/json/`:

- `<sessione>_1sec.json`: misurazioni associate ai punti GPS, usando il campione CSV più vicino entro 30 secondi; la frequenza dipende dalla traccia GPS.
- `<sessione>_2min.json`: medie delle misurazioni e delle coordinate per intervalli di due minuti.

I nomi includono il nome della sessione GPX; in caso di collisione viene aggiunto un suffisso con dispositivo e progressivo.

### Output aggregati

Quando sono presenti JSON di sessione, `dati/merge_json.py` li raggruppa per codice sensore, ordina le misurazioni dalla più recente e aggiorna in `dati/merged/`:

- `measurements_merged_1sec.json`: serie aggregate alla risoluzione di un secondo.
- `measurements_merged.json`: serie aggregate alla risoluzione di due minuti.
- `fashionuish_metadata.geojson`: metadati del progetto, creati al primo avvio dell'elaborazione se il file non esiste già.

Il registro `dati/_processati.json` è un file di servizio che memorizza le coppie di nomi CSV-GPX già completate; non è un risultato di misurazione. Gli input originali restano in `dati/csv/` e `dati/gpx/`.

Quando viene elaborata un'email con allegati CSV o GPX supportati, il testo del messaggio viene salvato in `email_scaricate/testi/` come file `.txt`.

## Struttura

```text
aggiorna_dati.py                avvia la procedura email o solo locale
leggi_email_outlook_desktop.py  legge la Posta in arrivo via Graph
config.example.json             modello della configurazione locale
requirements.txt                dipendenze Python
dati/
  correggi_csv_gpx.py           abbina e trasforma le coppie
  merge_json.py                 aggiorna i JSON aggregati
  src/                          moduli di supporto
  csv/ gpx/                     allegati in ingresso
  corretti/ json/ merged/       output generati
```

`config.json`, gli allegati e i risultati reali sono esclusi da Git. `dati/src/metadati_utils.py` include coordinate geografiche del progetto: verifica che siano adatte alla condivisione prima di pubblicare il repository.

Per il solo scaricamento degli allegati: `python .\leggi_email_outlook_desktop.py`. Per le opzioni: `python .\aggiorna_dati.py --help`.

## Crediti

Progetto realizzato in collaborazione con l'[Istituto di Tecnologie e Intelligenza Ambientale (ITIAm)](https://www.cnr.it/it/istituto/046/istituto-di-tecnologie-e-intelligenza-ambientale-itiam).
