# Only the web targets work until the core and API exist (M1+).
.PHONY: web-setup web-dev web-build web-test api-dev py-setup test gallery share apply undo

web-setup:
	cd web && npm install

web-dev:
	cd web && npm run dev

web-build:
	cd web && npm run build

web-test:
	cd web && npm test

# run the API on :8000 (start it before web-dev)
api-dev:
	python -m uvicorn api.main:app --reload --port 8000

py-setup:
	pip install -r requirements.txt

test:
	python -m pytest

# draw the missing or out-of-date preset pictures: make gallery [GENERATOR=vase]
GENERATOR ?= vase
gallery:
	python cli/main.py gallery $(GENERATOR)

# Two-way zip sync, see tools/README.md
share:
	python tools/share_sync.py pack

# usage: make apply ZIP=path/to/updated.zip
apply:
	python tools/share_sync.py apply $(ZIP)

undo:
	python tools/share_sync.py undo
