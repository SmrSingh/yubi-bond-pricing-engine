.PHONY: run local test
run:            ## one command: build container, run tests + end-to-end demo
	docker build -t yubi-bond-engine . && docker run --rm yubi-bond-engine
local:          ## same without Docker (Python 3.12)
	pip install -r requirements.txt && PYTHONPATH=src python -m pytest -q && PYTHONPATH=src python -m bondengine.run
test:
	PYTHONPATH=src python -m pytest -q
