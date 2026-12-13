.PHONY: install fetch test serve ask eval eval-regression gate compare docker-build docker-run

PROMPTFOO = npx --yes promptfoo@0.128.0

install:          ## Python dependencies for running and testing
	pip install -r requirements-dev.txt

fetch:            ## download the pinned help-center snapshot into data/
	python scripts/fetch_help_center.py

test:             ## unit tests (no API key needed)
	pytest -q

serve:            ## run the API locally on :8080
	uvicorn app.main:app --reload --port 8080

ask:              ## example question against the local API
	curl -s -X POST localhost:8080/chat -H 'Content-Type: application/json' \
	  -d '{"question": "How do I add an SSH key?"}' | python3 -m json.tool

eval:             ## run the 50-question eval with the active prompt, then the gate
	PROMPTFOO_PASS_RATE_THRESHOLD=0 $(PROMPTFOO) eval -c evals/promptfooconfig.yaml \
	  -o evals/results/latest.json --no-cache
	python -m evals.gate evals/results/latest.json

eval-regression:  ## run the eval with the deliberately broken prompt (expect a FAIL)
	PROMPT_VERSION=v3_regression PROMPTFOO_PASS_RATE_THRESHOLD=0 $(PROMPTFOO) eval \
	  -c evals/promptfooconfig.yaml -o evals/results/v3_regression.json --no-cache
	-python -m evals.gate evals/results/v3_regression.json --title "Regression demo"

compare:          ## which questions did the regression break?
	python -m research.regression_diff evals/results/latest.json evals/results/v3_regression.json

docker-build:
	docker build -t support-bot .

docker-run:
	docker run --rm -p 8080:8080 --env-file .env support-bot
