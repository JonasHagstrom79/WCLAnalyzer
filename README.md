# WCLAnalyzer

Analyserar Holy Paladin-prestanda per boss-encounter från Warcraftlogs Classic Era.

## Vad den visar

- Healing, HPS och overheal per boss
- Rank bland healers i raiden
- Casts (Flash of Light, Holy Shock, Divine Favor, Cleanse, Seals osv.)
- Consumes (Mageblood Elixir m.fl.)
- Blessings som applicerats på dig

## Krav

- Python 3.11+
- Conda (rekommenderat) eller valfri virtuell miljö
- Ett Warcraftlogs-konto med API-access

## Installation

```bash
conda create -n WCLAnalyzer python=3.11
conda activate WCLAnalyzer
pip install -r requirements.txt
```

## Konfiguration

Skapa en `.env`-fil i projektmappen:

```
WCL_CLIENT_ID=ditt-client-id
WCL_CLIENT_SECRET=din-client-secret
```

API-nycklar skapar du på: https://www.warcraftlogs.com/api/clients/

Ändra dessa variabler i `analyzer.py` för din karaktär:

```python
CHARACTER = "Vintersorg"
SERVER    = "skullflame"
REGION    = "eu"
```

## Användning

```bash
# Interaktivt — visar senaste 10 rapporter, välj kod för analys
python analyzer.py

# Direkt — analysera en specifik rapport
python analyzer.py HaAmPXG2FBgw8L1C
```
