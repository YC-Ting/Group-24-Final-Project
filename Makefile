.DEFAULT_GOAL := dev

.PHONY: dev
dev:
	@./scripts/run_local.sh; status=$$?; if [ $$status -eq 130 ]; then printf '\nStopped.\n'; else exit $$status; fi
