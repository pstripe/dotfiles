# Долгая команда завершилась → BEL. tmux помечает этим фоновую вкладку
# (зелёный ✓ в статус-баре, см. @tab-ind в tmux.conf) и снимает отметку при переходе.
# На видимой вкладке bell ничего не отмечает, а в Alacritty не уходит (bell-action none).
status is-interactive; or exit
set -q TMUX; or exit

set -g tmux_bell_threshold_ms 10000

function __tmux_bell_long_cmd --on-event fish_postexec
    test "$CMD_DURATION" -ge $tmux_bell_threshold_ms; and printf '\a'
end
