# HypeDE: исправление опечаток в командах для fish (любой терминал).
# Набрали «tastgrtch» — fish спросит, запустить ли «fastfetch». Включается
# и выключается в «Настройки» → «Приложения» → «Терминал». Свой обработчик
# в ~/.config/fish/config.fish главнее этого.
if status is-interactive; and test -x @LIBEXECDIR@/hypede-did-you-mean
    function fish_command_not_found
        set -l fixed (@LIBEXECDIR@/hypede-did-you-mean $argv)
        and eval $fixed
    end
end
