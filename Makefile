.PHONY: dev tmux stop backend frontend frontend-old reset reset-collectives reset-favorites check-ports

# Both ports of the stack. A second start would die inside a server with "Address already in use", so the start
# targets check them first and name the process that holds a port.
STACK_PORTS = 8000 8081

# The whole project in one terminal: the database, then the API (:8000) and the site (:8081, `frontend-next/`) side by side.
# Ctrl+C stops both. The migrations run first, so a fresh database is ready to use. A second start is refused, so that
# it cannot leave half a stack behind: the stack that runs in tmux is named, and a busy port is named with its process.
dev:
	@if tmux has-session -t music 2>/dev/null; then \
		echo 'The stack runs in tmux: `make tmux` opens it (or `make stop` first).'; \
		exit 1; \
	fi
	@$(MAKE) --no-print-directory check-ports
	docker compose up -d --wait db
	$(MAKE) --no-print-directory -j2 backend frontend

check-ports:
	@for port in $(STACK_PORTS); do \
		pid=$$(lsof -t -iTCP:$$port -sTCP:LISTEN 2>/dev/null | head -1); \
		if [ -n "$$pid" ]; then \
			echo "Port $$port is already in use by pid $$pid ($$(ps -o comm= -p $$pid)); stop that stack first."; \
			exit 1; \
		fi; \
	done

# The same in two panes of tmux, side by side, each one a terminal of its own (a pane that crashes stays open to show the
# error; the mouse picks a pane and scrolls). Ctrl+b d leaves it running, `make tmux` comes back, `make stop` ends it.
# A pane that has stopped (a crash, Ctrl+C) is started again on the next `make tmux`; a pane that still runs is left
# alone, so a running import is not killed, and a stopped pane is not started while its port is held by another stack.
# Inside tmux the target switches the current client instead of nesting a terminal in a terminal.
tmux:
	docker compose up -d --wait db
	@if tmux has-session -t music 2>/dev/null; then \
		for pane in $$(tmux list-panes -s -t music -F '#{pane_index} #{pane_dead}' | awk '$$2 == 1 { print $$1 }'); do \
			case $$pane in 0) port=8000 ;; 1) port=8081 ;; *) continue ;; esac; \
			pid=$$(lsof -t -iTCP:$$port -sTCP:LISTEN 2>/dev/null | head -1); \
			if [ -n "$$pid" ]; then \
				echo "Port $$port is already in use by pid $$pid ($$(ps -o comm= -p $$pid)); stop that stack first."; \
				exit 1; \
			fi; \
		done; \
	else \
		$(MAKE) --no-print-directory check-ports && \
		tmux new-session -d -s music -c $(CURDIR)/backend 'uv run alembic upgrade head && uv run fastapi dev' && \
		tmux set-option -t music remain-on-exit on && \
		tmux split-window -h -t music -c $(CURDIR)/frontend-next 'pnpm dev'; \
	fi
	@tmux set-option -t music remain-on-exit on
	@tmux set-option -t music mouse on
	@tmux list-panes -s -t music -F '#{pane_id} #{pane_dead}' | while read -r pane dead; do \
		if [ "$$dead" = 1 ]; then tmux respawn-pane -k -t "$$pane"; fi; \
	done
	@if [ -n "$$TMUX" ]; then tmux switch-client -t music; else tmux attach -t music; fi

stop:
	tmux kill-session -t music

backend:
	cd backend && uv run alembic upgrade head && uv run fastapi dev

frontend:
	cd frontend-next && pnpm dev

# The old site (Svelte UX, :8080), kept for comparison until it is deleted. It uses the same API.
frontend-old:
	cd frontend && pnpm dev

# A clean library: the database of the library is dropped and the migrations build its tables again. The volume of the
# database stays, so the collectives and the favorites (`make reset-collectives`, `make reset-favorites`) survive. Stop
# the backend first.
reset:
	docker compose up -d --wait db
	cd backend && uv run python -m music_backend.reset main && uv run alembic upgrade head

# The collectives alone: their database is dropped and made empty again, while the library stays as it is. Stop the
# backend first, as with `make reset`.
reset-collectives:
	docker compose up -d --wait db
	cd backend && uv run python -m music_backend.reset collectives

# The favorites alone, like the collectives: their own database is dropped and made empty again.
reset-favorites:
	docker compose up -d --wait db
	cd backend && uv run python -m music_backend.reset favorites
