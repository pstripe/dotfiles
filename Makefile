# TODO: add `clean` target

CONFIG_DIR = ${HOME}/.config
LOCAL_DIR  = ${HOME}/.local
LOCAL_LIB_DIR  = ${LOCAL_DIR}/lib

# Configs
EXTRA_CONFIGS  := $(addprefix ${CONFIG_DIR}/,nvim tmux)
CONFIG_TARGETS := $(addprefix ${CONFIG_DIR}/,aerospace alacritty bat codebook git ghostty helix nix opencode fish bottom lazygit yazi)
CONFIG_TARGETS += $(addprefix ${CONFIG_DIR}/,phpactor)
# colima/ also receives the VM state; colima/.gitignore keeps only the template.
CONFIG_TARGETS += $(addprefix ${CONFIG_DIR}/,colima)
HOME_TARGETS   := $(addprefix ${HOME}/,.editorconfig .zshrc .zshenv justfile)
LIB_TARGETS    := $(addprefix ${LOCAL_LIB_DIR}/,just)
# terminfo из nix-пакетов (alacritty, tmux-256color): ncurses ищет ~/.terminfo первым.
TERMINFO_TARGET := ${HOME}/.terminfo
# Сервер tmux как LaunchAgent — переживает Force Quit терминала (см. tmux/tmux-server.plist.in).
TMUX_AGENT := ${HOME}/Library/LaunchAgents/local.tmux.server.plist

.PHONY: configs
configs: ${CONFIG_TARGETS} ${HOME_TARGETS} ${LIB_TARGETS} ${TERMINFO_TARGET} ${TMUX_AGENT}

# Перегенерирует plist при изменении шаблона и перезагружает агент. Работающий
# сервер tmux не трогает: bootout завершает только процесс агента, а если сервер
# был запущен не агентом, агент сразу выходит (tmux -D при живом сервере).
${TMUX_AGENT}: ${CURDIR}/tmux/tmux-server.plist.in
	@echo "Installing $@"
	mkdir -p $(dir $@)
	sed 's|@HOME@|${HOME}|g' $< > $@
	-launchctl bootout gui/$$(id -u) $@ 2>/dev/null
	launchctl bootstrap gui/$$(id -u) $@

# TODO: remove PHONY somehow and add as packages dependency
.PHONY: nix
nix:
	curl -L https://nixos.org/nix/install | sh

.PHONY: brew
brew:
	# TODO: it checks for root inside script which is not allowed inside make
	/bin/bash -c "$$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"

.PHONY: nushell
nushell:
	nix profile add nixpkgs#nushell

.PHONY: uv
uv:
	nix profile add nixpkgs#uv

.PHONY: bootstrap
bootstrap: nix brew nushell uv configs

${CONFIG_DIR}:
	mkdir ${CONFIG_DIR}

${LOCAL_DIR}:
	mkdir ${LOCAL_DIR}

${LOCAL_LIB_DIR}:
	mkdir ${LOCAL_LIB_DIR}

${CONFIG_TARGETS}: ${CONFIG_DIR}
	@echo "Installing config $@"
	ln -s ${CURDIR}/$(notdir $@) $@

${EXTRA_CONFIGS}: ${CONFIG_DIR}
	@echo "Installing config $@"
	ln -s ${CURDIR}/$(notdir $@) $@

${HOME_TARGETS}:
	@echo "Installing config $@"
	ln -s ${CURDIR}/home/$(subst .,,$(notdir $@)) $@

${TERMINFO_TARGET}:
	@echo "Installing $@"
	ln -s ${HOME}/.nix-profile/share/terminfo $@

TARGET_MACHINE = ?personal

${LIB_TARGETS}: ${LOCAL_DIR} ${LOCAL_LIB_DIR}
ifeq ($(TARGET_MACHINE), personal)
	@echo "Installing lib $@"
	ln -s ${CURDIR}/$(notdir $@) $@
endif

# Ubuntu Sans Mono NFP + missing TUI symbols (◯ ⏺ ✳ ⎿ ...) fitted into the cell.
# Needs UbuntuSansMonoNerdFontPropo-*.ttf in ~/Library/Fonts; see fonts/build-ubuntu-plus.py.
FONTS_PY_EXPR := let p = import (builtins.getFlake "nixpkgs") {}; in p.python3.withPackages (ps: [ ps.fonttools ])

.PHONY: fonts
fonts:
	PY=$$(nix build --no-link --print-out-paths --impure --expr '${FONTS_PY_EXPR}')/bin/python3 && \
	DEJAVU=$$(nix build --no-link --print-out-paths nixpkgs#dejavu_fonts)/share/fonts/truetype && \
	JULIA=$$(nix build --no-link --print-out-paths nixpkgs#julia-mono)/share/fonts/truetype && \
	$$PY ${CURDIR}/fonts/build-ubuntu-plus.py --src ${HOME}/Library/Fonts --out ${HOME}/Library/Fonts --dejavu $$DEJAVU --julia $$JULIA
