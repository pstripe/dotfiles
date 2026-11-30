#!/bin/sh
# Хук Claude Code → состояние окна tmux в опции @claude (working | input | done).
# Статус-бар рисует по нему значок на вкладке (см. @claude-ind в tmux.conf).
# Подключается в ~/.claude/settings.json: UserPromptSubmit/PostToolUse → working,
# Notification → input, Stop → done, SessionEnd → clear.
cat >/dev/null # JSON хука на stdin не нужен
[ -n "$TMUX_PANE" ] || exit 0
t=$TMUX_PANE

case "$1" in
working)
	tmux set -w -t "$t" @claude working
	;;
input)
	# Только если идёт работа: idle_prompt после Stop не должен перебивать done.
	[ "$(tmux show -wqv -t "$t" @claude)" = working ] && tmux set -w -t "$t" @claude input
	;;
done)
	# Вкладку и так видно — отмечать нечего.
	if [ "$(tmux display -p -t "$t" '#{&&:#{window_active},#{session_attached}}')" = 1 ]; then
		tmux set -wu -t "$t" @claude
	else
		tmux set -w -t "$t" @claude done
	fi
	;;
clear)
	tmux set -wu -t "$t" @claude
	;;
esac
exit 0
