# Only the web targets work until the core and API exist (M1+).
.PHONY: web-setup web-dev web-build

web-setup:
	cd web && npm install

web-dev:
	cd web && npm run dev

web-build:
	cd web && npm run build
