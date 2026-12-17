# Northfield Marketplace

Multi-vendor marketplace for plants, books, electronics and furniture, written from the analysis
and design in Chapters 1 to 5. Python 3.12, SQLite, four layers.

## Run

```
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env              # add GEMINI_API_KEY, only the chat assistant needs it
.venv/bin/python seed.py --reset  # deletes the local database and creates the demo data
.venv/bin/python app.py           # http://127.0.0.1:8000
```

The first image or meaning-based search downloads CLIP and the first voice search downloads
Whisper. Both then run on this machine. Without a Gemini key the assistant shows the approved
passages instead of a written answer.

Demo accounts, all with the password `northfield`: `customer@`, `green@`, `pages@`, `volt@`, `oak@`,
`corner@`, `leaf@`,
`byte@`, `nest@` (sellers), `mai@`, `khoa@`, `an@` (customers with past orders), `admin@`,
`support@` and `manager@northfield.test`.

## Structure

| Folder | Content |
|---|---|
| `domain` | Entities and their rules |
| `application/service` | Use cases, transactions and access checks |
| `infrastructure` | Repositories, search indexes, CLIP, Whisper, Gemini, payment gateway |
| `presentation` | Controllers and the web interface |
| `app.py` | Wires the layers together |
| `seed.py`, `tools` | Demo catalogue (58 products, 8 shops), drawn product pictures, past orders |
| `DESIGN_ADDITIONS.md` | What the code adds to the diagrams |

## Test

`.venv/bin/python -m unittest discover -s tests -t .`

`tests/test_design.py` compares the code with every class, attribute and operation of the original
Visual Paradigm skeleton, recorded in `tests/design_signatures.json`.
# pttk
