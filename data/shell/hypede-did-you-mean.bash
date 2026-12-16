# HypeDE: исправление опечаток в командах для bash. Подключается в
# терминале HypeDE и в консоли входа (/etc/profile.d). Свой
# command_not_found_handle (например, от pkgfile) остаётся главным.
if [[ $- == *i* && -x @LIBEXECDIR@/hypede-did-you-mean ]] && ! declare -F command_not_found_handle >/dev/null; then
    command_not_found_handle() {
        local fixed
        if fixed=$(@LIBEXECDIR@/hypede-did-you-mean "$@"); then
            eval "$fixed"
            return $?
        fi
        return 127
    }
fi
