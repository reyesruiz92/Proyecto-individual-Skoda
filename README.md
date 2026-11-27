# Electrified Cars in Mexico: Škoda Market Entry

A Streamlit dashboard about Mexico's light-vehicle market, built with INEGI's *Registro Administrativo de la
Industria Automotriz de Vehículos Ligeros* (RAIAVL).

- **Role:** market analyst at Škoda, the Czech brand of the Volkswagen Group, which does not sell cars in Mexico yet.
- **Stakeholders:** the leadership team for the Mexico launch: general management, sales, and the dealership team.
- **Decision:** when to enter, in which states to open the first dealerships, which technology to sell
  (hybrid, plug-in hybrid or battery EV), and who to compete against.

## Dashboard tabs

| Tab | Question it answers |
|---|---|
| Context | Who I am, who the dashboard is for, which data I used and how to read the charts |
| Is it time? | How big the electrified market is and how fast it grows compared with the total market |
| Where? | How sales are split between Mexico City and the candidate states |
| Which technology? | Which type sells the most and which grows the fastest |
| Against whom? | How much Chinese brands have grown and what changed with the January 2026 tariffs |
| Recommendation | When, where, what and against whom, plus what to watch |
| Data | Which brands report each year, data limitations, figure status and downloads |

Filters: years, car type, candidate states, vehicle segment and brand origin. Titles and conclusions are computed
from the data, so they update with the filters.

## Data

Two RAIAVL tables downloaded from [inegi.org.mx/datosprimarios/iavl](https://www.inegi.org.mx/datosprimarios/iavl/)
in November 2026: one CSV per year, January 2016 to October 2026 (22 files in `data/raw/`).

| Table | Files | Used for |
|---|---|---|
| Sales of hybrid and electric vehicles | `raiavl_hibrido_mensual_tr_cifra_2016.csv` … `_2026.csv` | Units by technology (HEV, PHEV, BEV) and state |
| Retail sales of light vehicles | `raiavl_venta_mensual_tr_cifra_2016.csv` … `_2026.csv` | Total market, brand, segment, brand origin and import country |

- 2016–2022 are final figures; 2023–2026 are revised figures; 2026 covers January–October.
- BYD has never reported to the registry. Chirey and Omoda stopped reporting in March 2025 and MOTORNATION in
  June 2026. GAC joined with data back to January 2024. Electrified and Chinese-brand figures are therefore a floor.

## Project structure

| File | What it does |
|---|---|
| `limpieza.py` | Loads the INEGI CSVs, cleans them (dates, brand harmonization, zero-filling, country of origin), validates them and saves to `data/processed/` |
| `app.py` | Streamlit dashboard with Plotly charts |
| `data/raw/` | The 22 INEGI CSV files |
| `assets/skoda_logo.png` | Škoda logo (from Wikimedia Commons) |
| `.streamlit/config.toml` | Theme with Škoda's colors |
| `requirements.txt` | Python dependencies |

## How to run

```bash
pip install -r requirements.txt
python limpieza.py      # optional: cleans, validates and prints a summary
streamlit run app.py
```
